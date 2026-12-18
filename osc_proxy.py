#!/usr/bin/env python3
"""OSC proxy and packet decoder for debugging KAT traffic.

Listens on (listen_ip, listen_port), logs KAT messages (or all messages with --all),
forwards to (forward_ip, forward_port), and optionally listens on (forward_ip, response_port)
to log and forward responses to (listen_ip, reforward_port).
"""

import os
import sys
import argparse
import datetime
import json
import re
import threading

from pythonosc import dispatcher, osc_server, udp_client

from kat_codec import read_charset_format
from kat_protocol import (
    FOLLOW,
    PAGE_BASE,
    PAGE_FORMATS,
    SLOTS_PER_PAGE,
    SYMBOLS,
    infer_format_from_param_counts,
)

PREFIX = "/avatar/parameters/"
WIDE_START = SLOTS_PER_PAGE

CHAR_RE = re.compile(r"^KAT_CharSync(\d+)$")
PAGE_RE = re.compile(r"^KAT_PageSync(\d+)$")
KAT_OTHER_NAMES = {"KAT_Pointer", "KAT_Visible", "KAT_Speed"}

RESET = "\x1b[0m"
BOLD = "\x1b[1m"
DIM = "\x1b[2m"
RED = "\x1b[31m"
GREEN = "\x1b[32m"
YELLOW = "\x1b[33m"
BLUE = "\x1b[34m"
MAGENTA = "\x1b[35m"
CYAN = "\x1b[36m"

ADDR_COL_WIDTH = 35
RAW_COL_WIDTH = 30


def use_ansi_color(raw_mode: bool) -> bool:
    if raw_mode:
        return False
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    return sys.stdout.isatty()


def paint(text: str, code: str, enabled: bool) -> str:
    if not enabled or not code:
        return text
    return f"{code}{text}{RESET}"


def symbol_to_float_range(v: float) -> int:
    """float (-1..1) -> 8-bit symbol (0..254)"""
    k = int(round(v * 127.0))
    return k if k >= 0 else k + SYMBOLS


def is_kat_address(address: str) -> bool:
    if not address.startswith(PREFIX):
        return False
    name = address[len(PREFIX):]
    return bool(CHAR_RE.match(name) or PAGE_RE.match(name) or name in KAT_OTHER_NAMES)


class Charset:
    """Minimal mirror of kat_codec.Charset, for turning glyph indices back into text."""

    def __init__(self, narrow: str, wide: str, page_format: int = 2, color: list | None = None):
        self.narrow = narrow
        self.wide = wide
        self.page_format = page_format
        self.color = list(color or [])
        # emoji sit on the pages right after the wide text pages
        self.color_first = 1 + -(-len(wide) // 255)

    @classmethod
    def load(cls, path: str) -> "Charset":
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return cls(d["narrow"], d["wide"], read_charset_format(d), d.get("color"))

    def char_at(self, glyph_index: int) -> str:
        if 0 <= glyph_index < len(self.narrow):
            return self.narrow[glyph_index]
        j = glyph_index - WIDE_START
        if 0 <= j < len(self.wide):
            return self.wide[j]
        k = glyph_index - self.color_first * 255
        if 0 <= k < len(self.color):
            return self.color[k]
        return ""  # FOLLOW marker or unassigned cell


class KatDecoder:
    def __init__(self, charset: Charset | None, page_format: int | None = None):
        self.charset = charset
        self.explicit_format = charset.page_format if charset is not None else page_format
        self.chars: dict[int, float] = {}
        self.pages: dict[int, float] = {}

    def reset(self):
        self.chars = dict.fromkeys(self.chars, 0.0)
        self.pages = dict.fromkeys(self.pages, 0.0)

    def page_format(self) -> tuple[int | None, bool]:
        """(format, guessed). Explicit (charset / flag) wins; otherwise infer from the buffered parameter counts."""
        if self.explicit_format is not None:
            return self.explicit_format, False
        if self.chars and self.pages:
            return infer_format_from_param_counts(max(self.chars) + 1, max(self.pages) + 1), True
        return None, True

    def feed_char(self, i: int, v: float):
        self.chars[i] = v

    def feed_page(self, i: int, v: float):
        self.pages[i] = v

    def decode_symbol(self, v: float) -> int:
        return symbol_to_float_range(v)

    def decode_available(self) -> str:
        """Decode however many (char, page-pair) slots are currently buffered."""
        if not self.chars:
            return ""
        glyphs = []
        n = max(self.chars) + 1
        fmt, _guessed = self.page_format()
        for i in range(n):
            if i not in self.chars:
                glyphs.append(None)
                continue
            slot = self.decode_symbol(self.chars[i])
            if fmt is None:
                glyphs.append(None)
                continue
            if fmt == 3:
                if i not in self.pages:
                    glyphs.append(None)
                    continue
                page = self.decode_symbol(self.pages[i])
            else:
                pair_idx = i // 2
                if pair_idx not in self.pages:
                    glyphs.append(None)
                    continue
                pair = self.decode_symbol(self.pages[pair_idx])
                if pair >= PAGE_BASE * PAGE_BASE:
                    glyphs.append(None)  # not a valid format-2 pair: probably format-3 data
                    continue
                page = pair // PAGE_BASE if i % 2 == 0 else pair % PAGE_BASE
            glyphs.append(page * SLOTS_PER_PAGE + slot)

        parts = []
        for g in glyphs:
            if g is None:
                parts.append("?")
            elif g % SLOTS_PER_PAGE == FOLLOW and (g // SLOTS_PER_PAGE) == 0:
                continue  # right half of previous wide glyph, no separate char
            elif self.charset is not None:
                ch = self.charset.char_at(g)
                parts.append(ch if ch else "<TEST>" if g == (97 * SLOTS_PER_PAGE + 97) else f"<g{g}>")
            else:
                page, slot = divmod(g, SLOTS_PER_PAGE)
                parts.append(f"(p{page}:s{slot})")
        return "".join(parts)


def format_kat_detail(kind: str, body: str, text: str | None = None, accent: str = GREEN, color: bool = False) -> str:
    if not color:
        if text is not None:
            return f"{body}   | buffered text: {text!r}"
        return body

    colored_body = paint(body, accent, True)
    if text is not None:
        return f"{colored_body}  {paint('|', DIM, True)}  text={paint(repr(text), BOLD + CYAN, True)}"
    return colored_body


def decode_message(address: str, args, decoder: KatDecoder, color: bool = False):
    if not address.startswith(PREFIX):
        return None
    name = address[len(PREFIX):]

    m = CHAR_RE.match(name)
    if m and args:
        i = int(m.group(1))
        v = float(args[0])
        decoder.feed_char(i, v)
        symbol = decoder.decode_symbol(v)
        text = decoder.decode_available()
        body = f"CharSync[{i:<2}] = {v:+7.4f} -> slot {symbol:<3}"
        return format_kat_detail("char", body, text=text, accent=GREEN, color=color)

    m = PAGE_RE.match(name)
    if m and args:
        i = int(m.group(1))
        v = float(args[0])
        decoder.feed_page(i, v)
        symbol = decoder.decode_symbol(v)
        fmt, guessed = decoder.page_format()
        mark = "~" if guessed else ""
        text = decoder.decode_available()
        if fmt == 3:
            what = f"page {symbol:<3} for slot {i:<2}"
        elif fmt == 2:
            what = (
                f"pages ({symbol // PAGE_BASE:<2}, {symbol % PAGE_BASE:<2})"
                if symbol < PAGE_BASE * PAGE_BASE
                else f"symbol {symbol} (not a valid format-2 pair)"
            )
        else:
            what = f"symbol {symbol} (page format unknown yet)"
        body = f"PageSync[{i:<2}] = {v:+7.4f} -> {what:<24} [fmt {mark}{fmt}]"
        return format_kat_detail("page", body, text=text, accent=BLUE, color=color)

    if name == "KAT_Pointer" and args:
        v = args[0]
        is_reset = isinstance(v, (int, float)) and not isinstance(v, bool) and v == 255
        if is_reset:
            decoder.reset()
        reset_tag = "  (RESET)" if is_reset else ""
        body = f"Pointer = {v!r}{reset_tag}"
        return format_kat_detail("pointer", body, accent=RED if is_reset else YELLOW, color=color)

    if name == "KAT_Visible" and args:
        vis = bool(args[0])
        body = f"Visible = {vis}"
        return format_kat_detail("visible", body, accent=MAGENTA, color=color)

    if name == "KAT_Speed" and args:
        body = f"Speed = {float(args[0]):.4f}"
        return format_kat_detail("speed", body, accent=CYAN, color=color)

    return None


def print_osc_message(
    direction: str,
    address: str,
    args,
    decoder: KatDecoder,
    lock: threading.Lock,
    raw: bool,
    color: bool,
):
    is_kat = is_kat_address(address)
    ts = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
    raw_str = ", ".join(f"{a!r}" for a in args)
    with lock:
        kat = decode_message(address, args, decoder, color=color) if is_kat else None

    dir_tag = f"[{direction}]"
    if raw:
        print(f"[{ts}] {dir_tag} {address}  raw=[{raw_str}]", flush=True)
        if kat:
            print(f"               -> KAT: {kat}", flush=True)
    else:
        ts_part = paint(f"[{ts}]", DIM, color)
        dir_color = BLUE if direction == "RX" else GREEN
        dir_part = paint(f"{dir_tag:<4}", dir_color, color)
        addr_padded = f"{address:<{ADDR_COL_WIDTH}}"
        addr_color = CYAN if is_kat else DIM
        addr_part = paint(addr_padded, addr_color, color)
        raw_part = paint(f"raw=[{raw_str}]", YELLOW, color)
        if kat:
            raw_padded = f"raw=[{raw_str}]".ljust(RAW_COL_WIDTH)
            raw_part = paint(raw_padded, YELLOW, color)
            arrow = paint("=>", GREEN, color)
            print(f"{ts_part} {dir_part} {addr_part} {raw_part} {arrow} {kat}", flush=True)
        else:
            print(f"{ts_part} {dir_part} {addr_part} {raw_part}", flush=True)


def make_forward_handler(
    client: udp_client.SimpleUDPClient,
    decoder: KatDecoder,
    lock: threading.Lock,
    quiet: bool,
    raw: bool,
    show_all: bool,
):
    color = use_ansi_color(raw)

    def handler(address: str, *args):
        if not quiet and (show_all or is_kat_address(address)):
            print_osc_message("TX", address, args, decoder, lock, raw, color)
        client.send_message(address, args if len(args) != 1 else args[0])

    return handler


def make_response_handler(
    client: udp_client.SimpleUDPClient,
    decoder: KatDecoder,
    lock: threading.Lock,
    quiet: bool,
    raw: bool,
    show_all: bool,
):
    color = use_ansi_color(raw)

    def handler(address: str, *args):
        if not quiet and (show_all or is_kat_address(address)):
            print_osc_message("RX", address, args, decoder, lock, raw, color)
        client.send_message(address, args if len(args) != 1 else args[0])

    return handler


def main():
    parser = argparse.ArgumentParser(description="OSC proxy: logs, KAT-decodes, and forwards messages.")
    parser.add_argument("--listen-ip", default="127.0.0.1")
    parser.add_argument(
        "--listen-port",
        type=int,
        default=9002,
        help="Port this proxy listens on (default 9002)",
    )
    parser.add_argument("--forward-ip", default="127.0.0.1")
    parser.add_argument(
        "--forward-port",
        type=int,
        default=9000,
        help="Port to forward incoming messages to (default 9000)",
    )
    parser.add_argument("--rx", action="store_true", help="listens and reforwards the OSC return messages too")
    parser.add_argument(
        "--response-port",
        type=int,
        default=9001,
        help="Port that osc updates get returned from (default 9001)",
    )
    parser.add_argument(
        "--reforward-port",
        type=int,
        default=9003,
        help="Port to re-forward received response updates to (default 9003)",
    )
    parser.add_argument(
        "--charset",
        default=None,
        help="Path to a charset.json (narrow/wide fields) to render actual glyphs",
    )
    parser.add_argument(
        "--page-format",
        type=int,
        choices=sorted(PAGE_FORMATS),
        default=None,
        help="Page wire format when there is no --charset (2 or 3). Default: guess from PageSync count",
    )
    parser.add_argument("--all", action="store_true", help="Print all OSC messages, not just KAT parameters")
    parser.add_argument("--quiet", action="store_true", help="Don't print, just forward")
    parser.add_argument(
        "--raw",
        action="store_true",
        help="Print plain uncolored output without extra column alignment",
    )
    args = parser.parse_args()

    charset = Charset.load(args.charset) if args.charset else None
    if charset is not None and args.page_format is not None and args.page_format != charset.page_format:
        parser.error(f"--page-format {args.page_format} contradicts {args.charset} (format {charset.page_format})")

    decoder = KatDecoder(charset, args.page_format)
    lock = threading.Lock()
    client = udp_client.SimpleUDPClient(args.forward_ip, args.forward_port)
    if args.rx:
        reforward_client = udp_client.SimpleUDPClient(args.listen_ip, args.reforward_port)

    tx_disp = dispatcher.Dispatcher()
    tx_disp.set_default_handler(make_forward_handler(client, decoder, lock, args.quiet, args.raw, args.all))
    server = osc_server.ThreadingOSCUDPServer((args.listen_ip, args.listen_port), tx_disp)

    resp_server = None
    if args.rx:
        rx_disp = dispatcher.Dispatcher()
        rx_disp.set_default_handler(make_response_handler(reforward_client, decoder, lock, args.quiet, args.raw, args.all))
        resp_server = osc_server.ThreadingOSCUDPServer((args.forward_ip, args.response_port), rx_disp)
        threading.Thread(target=resp_server.serve_forever, name="osc-response-listener", daemon=True).start()

    print(
        f"OSC proxy listening on {args.listen_ip}:{args.listen_port}, ",
        f"forwarding to {args.forward_ip}:{args.forward_port} ",
        flush=True,
    )
    if resp_server is not None:
        print(f"Logging responses on {args.forward_ip}:{args.response_port}, ", 
              f"forwarding to {args.listen_ip}:{args.reforward_port} ",
              flush=True)
    if charset:
        print(f"KAT charset loaded from {args.charset} (page format {charset.page_format})", flush=True)
    print("Press Ctrl+C to stop.", flush=True)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.", flush=True)
    finally:
        if resp_server is not None:
            resp_server.shutdown()
            resp_server.server_close()
        server.server_close()


if __name__ == "__main__":
    main()