"""Color emoji collection, shortcode parsing, and deduplication."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

IMAGE_EXTS = (".png", ".webp", ".jpg", ".jpeg", ".gif", ".bmp")

# Image keys = plane-15 PUA (CUSTOM_BASE..SEQUENCE_BASE-1); sequences = SEQUENCE_BASE+.
CUSTOM_BASE = 0xF0000
SEQUENCE_BASE = 0xF8000
CUSTOM_LIMIT = SEQUENCE_BASE - CUSTOM_BASE

ALIAS_RE = re.compile(r"[a-z0-9_\-]{1,32}")

VS16 = "\ufe0f"
ZWJ = "\u200d"
KEYCAP = "\u20e3"


def normalize_alias(name: str) -> str:
    """Validate and normalize a shortcode (e.g. ':Sob:' -> 'sob')."""
    n = name.strip().strip(":").strip().lower()
    if not ALIAS_RE.fullmatch(n):
        raise ValueError(f"{name!r} can't be a shortcode: use 1-32 of a-z 0-9 _ - (no spaces, no '+')")
    return n


def split_emoji(text: str) -> list[str]:
    """Split an emoji string into individual emoji keys (preserving ZWJ, flags, skin tones, and keycaps)."""
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        j = i + 1
        cp = ord(text[i])
        if 0x1F1E6 <= cp <= 0x1F1FF and j < n and 0x1F1E6 <= ord(text[j]) <= 0x1F1FF:
            j += 1                                     # flag: two regional indicators
        while j < n:
            c = text[j]
            o = ord(c)
            if c in (VS16, KEYCAP) or 0x1F3FB <= o <= 0x1F3FF or 0xE0020 <= o <= 0xE007F:
                j += 1
            elif c == ZWJ and j + 1 < n:
                j += 2
            else:
                break
        out.append(text[i:j])
        i = j
    return [k for k in out if not k.isspace()]


@dataclass
class EmojiSet:
    color: list[str] = field(default_factory=list)
    aliases: dict[str, str] = field(default_factory=dict)
    sources: dict[str, str] = field(default_factory=dict)
    overridden: list[str] = field(default_factory=list)
    synonyms: dict[str, str] = field(default_factory=dict)
    merged: list[tuple[str, str]] = field(default_factory=list)

    def __bool__(self) -> bool:
        return bool(self.color)

    def pages(self) -> int:
        return -(-len(self.color) // 255)


def _plain(key: str) -> str:
    """Strip VS16 so text/emoji presentation variants compare equal."""
    return key.replace(VS16, "")


def file_digest(path: Path) -> str:
    """Return MD5 hex digest for file deduplication."""
    h = hashlib.md5(usedforsecurity=False)
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def collect_emoji(*, inline: str = "", emoji_dir: str | None = None) -> EmojiSet:
    """Collect inline emoji and image files from ``emoji_dir``, deduplicating identical files by MD5."""
    es = EmojiSet()

    for key in split_emoji(inline or ""):
        if key not in es.color:
            es.color.append(key)

    if not emoji_dir:
        return es
    d = Path(emoji_dir)
    if not d.is_dir():
        raise FileNotFoundError(f"emoji folder not found: {d}")

    # Pass 1: validate filenames before grouping
    seen_alias: dict[str, str] = {}
    seen_emoji: dict[str, str] = {}
    entries: list[tuple[Path, str, str]] = []
    for p in sorted(d.iterdir(), key=lambda q: q.name.lower()):
        if not p.is_file() or p.suffix.lower() not in IMAGE_EXTS:
            continue
        stem = p.stem
        if ALIAS_RE.fullmatch(stem.lower()):
            alias = stem.lower()
            if alias in seen_alias:
                raise ValueError(f"{p.name} and {seen_alias[alias]} would both be :{alias}:")
            seen_alias[alias] = p.name
            entries.append((p, "word", alias))
            continue
        keys = split_emoji(stem)
        if len(keys) == 1 and ord(keys[0][0]) > 0x7F:
            emoji = keys[0]
            if _plain(emoji) in seen_emoji:
                raise ValueError(f"{p.name} and {seen_emoji[_plain(emoji)]} are both pictures for {emoji}")
            seen_emoji[_plain(emoji)] = p.name
            entries.append((p, "emoji", emoji))
            continue
        normalize_alias(stem)

    # Dedupe identical images; emoji-named files win over shortcodes
    groups: dict[str, list[tuple[Path, str, str]]] = {}
    for entry in entries:
        groups.setdefault(file_digest(entry[0]), []).append(entry)

    custom = 0
    for group in groups.values():
        owner = next((e for e in group if e[1] == "emoji"), group[0])
        okind, ovalue = owner[1], owner[2]
        if okind == "word":
            if custom >= CUSTOM_LIMIT:
                raise ValueError(f"too many emoji images (the limit is {CUSTOM_LIMIT})")
            key = chr(CUSTOM_BASE + custom)
            custom += 1
            es.color.append(key)
        else:
            typed = next((k for k in es.color if _plain(k) == _plain(ovalue)), None)
            if typed is not None:                       # you typed it too: the picture wins over the font
                key = typed
                es.overridden.append(typed)
            else:
                key = ovalue
                es.color.append(key)
        es.sources[key] = owner[0].name

        for p, kind, value in group:
            if p is owner[0]:
                continue
            es.merged.append((p.name, owner[0].name))
            if kind == "word":
                es.aliases[value] = key
                continue
            if _plain(value) == _plain(key):
                continue
            typed = next((k for k in es.color if _plain(k) == _plain(value)), None)
            if typed is not None and typed != key:      # typed too, but its picture is the same as another glyph: use that one
                es.color.remove(typed)
                es.overridden.append(typed)
            es.synonyms[value] = key

        if okind == "word":
            es.aliases[ovalue] = key
    return es
