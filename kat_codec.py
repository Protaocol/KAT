"""KAT wire codec and charset model.

Glyph index: g = page * 255 + slot (slot 0..254).
  page 0:       narrow glyphs (1:2 cells, 16x8 grid, slots 0..127; slot 0 must be space, 254 is FOLLOW).
  pages 1..N:   wide glyphs (1:1 cells, 16x16 grid), rendered across [lead][FOLLOW].
  emoji pages:  RGBA pages right after the last wide text page, sharing the same [lead][FOLLOW] layout.

Wire encoding per pointer group of M slots:
  KAT_CharSync0..M-1:     slot (0..254) encoded as k/127 with k in -127..127.
  KAT_PageSync (fmt 2):   M/2 floats, pa * 15 + pb (pages 0..14).
  KAT_PageSync (fmt 3):   M floats, one page per slot (pages 0..253).
"""

import json
import math
import unicodedata

from kat_emoji import ALIAS_RE, SEQUENCE_BASE, VS16

from kat_protocol import (          # noqa: F401
    FOLLOW,
    MAX_WIDE,
    NARROW_CELLS,
    PAGE_BASE,
    PAGE_FORMAT,
    PAGE_FORMAT_DEFAULT,
    SLOTS_PER_PAGE,
    SYMBOLS,
    PageFormatError,
    bits_per_slot,
    check_format,
    max_page,
    max_wide,
    page_param_count,
    wide_pages,
)

WIDE_START = SLOTS_PER_PAGE
BLANK = 0


class GlyphRangeError(ValueError):
    """Glyph index cannot be represented in the selected page format."""


class KatFormatMismatch(PageFormatError):
    """Client page format does not match the avatar's parameter layout."""


def max_glyph_index(page_format: int = PAGE_FORMAT_DEFAULT) -> int:
    return (max_page(page_format) + 1) * SLOTS_PER_PAGE - 1


def required_page_format(wide_count: int) -> int | None:
    """Smallest page format supporting ``wide_count`` wide glyphs, or None if too large."""
    for fmt in (2, 3):
        if wide_count <= max_wide(fmt):
            return fmt
    return None


def read_charset_format(d: dict) -> int:
    """Return page format from charset.json / atlas_meta.json (defaults to 2 if omitted)."""
    vals = {k: d[k] for k in ("page_format", "format") if k in d}
    for k, v in vals.items():
        if isinstance(v, bool) or not isinstance(v, int):
            raise PageFormatError(f"charset field {k!r} must be an integer page format, got {v!r}")
        check_format(v)
    if len(set(vals.values())) > 1:
        raise PageFormatError(f"charset fields disagree about the page format: {vals}. Keep one, or make them equal.")
    return next(iter(vals.values()), PAGE_FORMAT_DEFAULT)


def symbol_to_float(s: int) -> float:
    if not 0 <= s < SYMBOLS:
        raise ValueError(f"symbol {s} out of range 0..{SYMBOLS - 1}")
    k = s if s <= 127 else s - SYMBOLS
    return k / 127.0


def float_to_symbol(v: float) -> int:
    k = int(round(v * 127.0))
    return k if k >= 0 else k + SYMBOLS


def page_slot(glyph_index: int) -> tuple[int, int]:
    return divmod(glyph_index, SLOTS_PER_PAGE)


def encode_group(glyph_indices: list[int], page_format: int = PAGE_FORMAT_DEFAULT) -> tuple[list[float], list[float]]:
    """Encode M glyph indices into (char_floats, page_floats) for the given page format."""
    check_format(page_format)
    top = max_page(page_format)
    slots, pages = [], []
    for g in glyph_indices:
        if g < 0:
            raise GlyphRangeError(f"format {page_format}: glyph index {g} is negative")
        page, slot = page_slot(g)
        if page > top:
            hint = " (this charset needs page format 3)" if page_format == 2 and page <= max_page(3) else ""
            raise GlyphRangeError(
                f"format {page_format}: glyph index {g} -> page {page}, but pages must be 0..{top}"
                f" (max glyph index {max_glyph_index(page_format)}){hint}"
            )
        slots.append(slot)
        pages.append(page)
    char_floats = [symbol_to_float(s) for s in slots]
    if page_format == 3:
        return char_floats, [symbol_to_float(p) for p in pages]
    page_floats = []
    for j in range(0, len(pages), 2):
        pb = pages[j + 1] if j + 1 < len(pages) else 0
        page_floats.append(symbol_to_float(pages[j] * PAGE_BASE + pb))
    return char_floats, page_floats


def decode_group(char_floats: list[float], page_floats: list[float], page_format: int = PAGE_FORMAT_DEFAULT) -> list[int]:
    """Decode (char_floats, page_floats) back into glyph indices."""
    check_format(page_format)
    need = page_param_count(len(char_floats), page_format)
    if len(page_floats) < need:
        raise ValueError(f"format {page_format}: {len(char_floats)} chars need {need} page floats, got {len(page_floats)}")
    out = []
    for i, c in enumerate(char_floats):
        if page_format == 3:
            page = float_to_symbol(page_floats[i])
            if page > max_page(3):
                raise GlyphRangeError(f"format 3: page symbol {page} > {max_page(3)}")
        else:
            pair = float_to_symbol(page_floats[i // 2])
            if pair >= PAGE_BASE * PAGE_BASE:
                raise GlyphRangeError(
                    f"format 2: page-pair symbol {pair} >= {PAGE_BASE * PAGE_BASE}; not a valid format-2 pair "
                    "(was this data encoded using the wrong page format?)")
            page = pair // PAGE_BASE if i % 2 == 0 else pair % PAGE_BASE
        out.append(page * SLOTS_PER_PAGE + float_to_symbol(c))
    return out


class Charset:
    def __init__(self, narrow: str, wide: str, fallback: str = "?", page_format: int = PAGE_FORMAT_DEFAULT,
                 color: list[str] | None = None, emoji_aliases: dict[str, str] | None = None,
                 color_sources: dict[str, str] | None = None, emoji_synonyms: dict[str, str] | None = None):
        check_format(page_format)
        self.page_format = page_format
        if not narrow or narrow[0] != " ":
            raise ValueError("narrow[0] must be a space (blank slot)")
        if len(narrow) > NARROW_CELLS:
            raise ValueError(f"{len(narrow)} narrow glyphs > {NARROW_CELLS} cells")
        if len(wide) > max_wide(page_format):
            need = required_page_format(len(wide))
            hint = f"; that many needs page format {need}" if need else "; too many for any page format"
            raise ValueError(f"format {page_format}: {len(wide)} wide glyphs > {max_wide(page_format)} "
                             f"({wide_pages(page_format)} pages x {SLOTS_PER_PAGE}){hint}")
        if len(set(narrow + wide)) != len(narrow) + len(wide):
            raise ValueError("duplicate glyphs in charset")
        self.narrow, self.wide = narrow, wide
        self._index = {c: i for i, c in enumerate(narrow)}
        self._index.update({c: WIDE_START + j for j, c in enumerate(wide)})
        self._cache: dict[str, int] = {}
        self.fallback_index = self._index.get(fallback, BLANK)
        self._init_color(list(color or []), dict(emoji_aliases or {}), dict(color_sources or {}), dict(emoji_synonyms or {}))

    # ------------------------------------------------------------------ emoji

    def _init_color(self, color: list[str], aliases: dict[str, str], sources: dict[str, str],
                    synonyms: dict[str, str] | None = None) -> None:
        text_pages = math.ceil(len(self.wide) / SLOTS_PER_PAGE)
        color_pages = math.ceil(len(color) / SLOTS_PER_PAGE)
        if text_pages + color_pages > wide_pages(self.page_format):
            raise ValueError(
                f"format {self.page_format}: {len(self.wide)} wide glyphs need {text_pages} page(s) and {len(color)} emoji "
                f"need {color_pages}, but there are only {wide_pages(self.page_format)} wide pages. Emoji pages use up page "
                "numbers too: use fewer wide glyphs, or switch to page format 3.")
        if any(not isinstance(k, str) or not k for k in color):
            raise ValueError("emoji keys must be non-empty strings")
        if len(set(color)) != len(color):
            raise ValueError("the same emoji is listed twice in the charset")
        clash = [k for k in color if k in self._index]
        if clash:
            raise ValueError(f"{''.join(clash[:10])!r} is both an emoji and a normal text glyph in this charset")
        for k in sources:
            if k not in color:
                raise ValueError(f"color_sources has an entry for {k!r}, which isn't one of the emoji")
        self.color = color
        self.color_sources = sources
        self.color_first_page = 1 + text_pages
        self.color_page_count = color_pages
        base = self.color_first_page * SLOTS_PER_PAGE
        # Runtime single-char stand-ins for multi-codepoint emoji sequences (never persisted).
        self._seq_map: dict[str, str] = {}
        for j, key in enumerate(color):
            if len(key) == 1:
                self._index[key] = base + j
            else:
                ph = chr(SEQUENCE_BASE + j)
                self._seq_map[key] = ph
                self._index[ph] = base + j
                self._index[key] = base + j        # allow index_of() with the full sequence
        self._seq_lens = sorted({len(k) for k in self._seq_map}, reverse=True)
        self.emoji_aliases: dict[str, str] = {}
        for name, key in aliases.items():
            if not ALIAS_RE.fullmatch(name):
                raise ValueError(f"{name!r} isn't a valid shortcode (use 1-32 of a-z 0-9 _ -, lower case)")
            if key not in color:
                raise ValueError(f":{name}: points at {key!r}, which isn't one of the emoji")
            self.emoji_aliases[name] = key
        self._max_alias = max((len(n) for n in self.emoji_aliases), default=0)
        self.emoji_synonyms: dict[str, str] = {}
        self._syn_single: dict[str, str] = {}
        for syn, key in (synonyms or {}).items():
            if not syn or not isinstance(syn, str) or syn[0].isascii():
                raise ValueError(f"emoji synonym {syn!r} must be an emoji")
            if key not in color:
                raise ValueError(f"emoji synonym {syn!r} points at {key!r}, which isn't one of the emoji")
            if syn in color or syn in self._index:
                raise ValueError(f"emoji synonym {syn!r} is already a glyph of its own")
            self.emoji_synonyms[syn] = key
            ph = self._glyph_char(key)
            if len(syn) == 1:
                self._syn_single[syn] = ph
            else:
                self._seq_map[syn] = ph
            self._index[syn] = self._index[ph]
        self._seq_lens = sorted({len(k) for k in self._seq_map}, reverse=True)
        self.has_color = bool(color)

    def _glyph_char(self, key: str) -> str:
        """Single layout character representing this emoji key."""
        return key if len(key) == 1 else self._seq_map[key]

    def expand_emoji(self, text: str) -> str:
        """Replace ``:shortcode:`` and multi-codepoint emoji with single-char layout keys."""
        if not self.has_color:
            return text
        out: list[str] = []
        i, n = 0, len(text)
        color_single = {k for k in self.color if len(k) == 1}
        while i < n:
            c = text[i]
            if c == ":" and self._max_alias:
                j = text.find(":", i + 1, i + 2 + self._max_alias)
                if j > i + 1:
                    key = self.emoji_aliases.get(text[i + 1:j].lower())
                    if key is not None:
                        out.append(self._glyph_char(key))
                        i = j + 1
                        continue
            if c in self._syn_single:
                out.append(self._syn_single[c])
                i += 1
                if i < n and text[i] == VS16:
                    i += 1
                continue
            if self._seq_lens and ord(c) > 0x7F:
                hit = None
                for length in self._seq_lens:           # longest match first
                    ph = self._seq_map.get(text[i:i + length])
                    if ph is not None:
                        hit = (ph, length)
                        break
                if hit:
                    out.append(hit[0])
                    i += hit[1]
                    continue
            out.append(c)
            i += 1
            if c in color_single and i < n and text[i] == VS16:
                i += 1
        return "".join(out)

    def is_color(self, glyph_index: int) -> bool:
        lo = self.color_first_page * SLOTS_PER_PAGE
        return self.has_color and lo <= glyph_index < lo + len(self.color)

    @classmethod
    def load(cls, path: str, fallback: str = "?", page_format: int | None = None) -> "Charset":
        """Load a charset JSON file and optionally assert its ``page_format``."""
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        fmt = read_charset_format(d)
        if page_format is not None and page_format != fmt:
            raise PageFormatError(f"{path} is a format-{fmt} charset but format {page_format} was requested")
        return cls(d["narrow"], d["wide"], fallback, page_format=fmt, color=d.get("color"),
                   emoji_aliases=d.get("emoji_aliases"), color_sources=d.get("color_sources"),
                   emoji_synonyms=d.get("emoji_synonyms"))

    def to_json_dict(self) -> dict:
        """Serialize charset to a JSON-compatible dictionary."""
        d = {
            "format": self.page_format,
            "page_format": self.page_format,
            "narrow": self.narrow,
            "wide": self.wide,
            "pages": self.pages,
        }
        if self.has_color:
            d["color"] = self.color
            d["emoji_aliases"] = self.emoji_aliases
            if self.emoji_synonyms:
                d["emoji_synonyms"] = self.emoji_synonyms
            if self.color_sources:
                d["color_sources"] = self.color_sources
        return d

    @property
    def sdf_pages(self) -> int:
        """Number of SDF pages (page 0 plus wide text pages)."""
        return 1 + math.ceil(len(self.wide) / SLOTS_PER_PAGE)

    @property
    def pages(self) -> int:
        """Total pages (SDF pages plus emoji pages)."""
        return self.sdf_pages + self.color_page_count

    @staticmethod
    def is_wide(glyph_index: int) -> bool:
        return glyph_index >= WIDE_START

    def index_of(self, ch: str) -> int:
        """Exact match, else NFKC fold to a single char (fullwidth '１' -> '1'), else fallback."""
        hit = self._cache.get(ch)
        if hit is not None:
            return hit
        i = self._index.get(ch)
        if i is None:
            folded = unicodedata.normalize("NFKC", ch)
            i = self._index.get(folded) if len(folded) == 1 else None
        if i is None:
            i = self.fallback_index
        self._cache[ch] = i
        return i

    def contains(self, ch: str) -> bool:
        """True if ``ch`` (or its single-char NFKC fold) is in this charset."""
        if ch in self._index:
            return True
        folded = unicodedata.normalize("NFKC", ch)
        return len(folded) == 1 and folded in self._index

    def char_at(self, glyph_index: int) -> str:
        if 0 <= glyph_index < len(self.narrow):
            return self.narrow[glyph_index]
        j = glyph_index - WIDE_START
        if 0 <= j < len(self.wide):
            return self.wide[j]
        k = glyph_index - self.color_first_page * SLOTS_PER_PAGE
        if self.has_color and 0 <= k < len(self.color):
            return self.color[k]
        return ""      # FOLLOW marker or unassigned cell
