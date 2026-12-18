from __future__ import annotations

import argparse
import sys
import unicodedata
from pathlib import Path

from opencc import OpenCC
from wordfreq import zipf_frequency


# Zipf frequency floor for CJK characters (wordfreq scale).
DEFAULT_CJK_MIN_ZIPF = 3.0

CHINESE_PUNCTUATION = set(
    """
    ，。；：？！、·…
    —–‐-﹣－〜～
    「」『』【】〔〕〖〗〘〙〚〛
    《》〈〉
    （）［］｛｝
    “”‘’‘’
    ﹁﹂﹃﹄
    〃々〆〇
    ※
    nbsp
    """.replace("nbsp", "")
)

COMMON_SYMBOLS = set(
    """
    ° ℃ ℉
    © ® ™
    § ¶
    † ‡
    №
    ± × ÷
    = ≠ ≈ ≃
    ≤ ≥
    < > ≪ ≫
    ± ∓
    ∞
    √
    ∑ ∏
    ∂
    ∆
    °
    $ € £ ¥ ₩ ₽
    """
)

COMMON_MISC_SYMBOLS = set(
    """
    @ # % & + - * / \\ = _ ^ | ~ ` !
    """.replace(" ", "").replace("\n", "")
)

FULLWIDTH_START = 0xFF01
FULLWIDTH_END = 0xFF5E
IDEOGRAPHIC_SPACE = "\u3000"


def is_ascii_printable(ch: str) -> bool:
    cp = ord(ch)
    return 0x20 <= cp <= 0x7E


def is_fullwidth_ascii(ch: str) -> bool:
    cp = ord(ch)
    return FULLWIDTH_START <= cp <= FULLWIDTH_END


def is_latin(ch: str) -> bool:
    return "LATIN" in unicodedata.name(ch, "")


def is_cjk_unified_ideograph(ch: str) -> bool:
    """True for CJK Unified Ideographs BMP and Extension A (excludes Compatibility and Extensions B-F)."""
    cp = ord(ch)
    return (0x4E00 <= cp <= 0x9FFF) or (0x3400 <= cp <= 0x4DBF)


def is_bad_control_or_format(ch: str) -> bool:
    return unicodedata.category(ch) in {"Cc", "Cf"}


def is_allowed_non_cjk(ch: str) -> bool:
    if is_ascii_printable(ch) or is_fullwidth_ascii(ch) or is_latin(ch):
        return True
    if ch in CHINESE_PUNCTUATION or ch in COMMON_SYMBOLS or ch in COMMON_MISC_SYMBOLS:
        return True
    return ch == IDEOGRAPHIC_SPACE


class GlyphFilter:
    def __init__(
        self,
        cjk_min_zipf: float = DEFAULT_CJK_MIN_ZIPF,
        keep_file: Path | None = None,
        verbose: bool = False,
    ) -> None:
        self.cc = OpenCC("t2s")
        self.cjk_min_zipf = cjk_min_zipf
        self.verbose = verbose

        self.manual_keep: set[str] = set()

        if keep_file is not None:
            self.load_keep_file(keep_file)

        self.freq_cache: dict[str, float] = {}

    def load_keep_file(self, path: Path) -> None:
        try:
            data = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise SystemExit(f"Could not read keep file {path}: {exc}")

        for ch in data:
            if not ch.isspace():
                self.manual_keep.add(ch)

    def cjk_frequency(self, ch: str) -> float:
        if ch not in self.freq_cache:
            self.freq_cache[ch] = zipf_frequency(ch, "zh")
        return self.freq_cache[ch]

    def is_traditional_variant(self, ch: str) -> bool:
        return self.cc.convert(ch) != ch

    def should_keep(self, ch: str) -> bool:
        if ch in self.manual_keep:
            return True
        if is_bad_control_or_format(ch):
            return False
        if is_allowed_non_cjk(ch):
            return True
        if not is_cjk_unified_ideograph(ch):
            return False
        if self.is_traditional_variant(ch):
            return False
        return self.cjk_frequency(ch) >= self.cjk_min_zipf


def filter_glyphs(
    input_path: Path,
    output_path: Path,
    cjk_min_zipf: float,
    keep_file: Path | None,
    verbose: bool,
) -> None:
    try:
        text = input_path.read_text(encoding="utf-8")
    except OSError as exc:
        raise SystemExit(f"Could not read input file {input_path}: {exc}")

    glyph_filter = GlyphFilter(
        cjk_min_zipf=cjk_min_zipf,
        keep_file=keep_file,
        verbose=verbose,
    )

    kept: list[str] = []
    seen: set[str] = set()

    # Track why things disappear, which is useful for tuning the threshold.
    stats = {
        "input_codepoints": 0,
        "kept": 0,
        "duplicate": 0,
        "control_or_format": 0,
        "not_allowed_script_or_symbol": 0,
        "traditional": 0,
        "rare_cjk": 0,
    }

    for ch in text:
        # Newlines are just separators in the glyph inventory.
        if ch in "\r\n":
            continue

        stats["input_codepoints"] += 1

        if ch in seen:
            stats["duplicate"] += 1
            continue

        # Manual override.
        if ch in glyph_filter.manual_keep:
            seen.add(ch)
            kept.append(ch)
            stats["kept"] += 1
            continue

        if is_bad_control_or_format(ch):
            stats["control_or_format"] += 1
            continue

        if is_allowed_non_cjk(ch):
            seen.add(ch)
            kept.append(ch)
            stats["kept"] += 1
            continue

        if not is_cjk_unified_ideograph(ch):
            stats["not_allowed_script_or_symbol"] += 1
            continue

        if glyph_filter.is_traditional_variant(ch):
            stats["traditional"] += 1
            continue

        freq = glyph_filter.cjk_frequency(ch)

        if freq < cjk_min_zipf:
            stats["rare_cjk"] += 1
            continue

        seen.add(ch)
        kept.append(ch)
        stats["kept"] += 1

    # Sort frequency-ranked CJK ideographs first for build_charset.py, followed by non-CJK by codepoint.
    kept.sort(
        key=lambda ch: (
            0,
            -glyph_filter.cjk_frequency(ch),
            ord(ch),
        )
        if is_cjk_unified_ideograph(ch)
        else (1, 0.0, ord(ch))
    )

    try:
        output_path.write_text(
            "".join(ch + "\n" for ch in kept),
            encoding="utf-8",
            newline="\n",
        )
    except OSError as exc:
        raise SystemExit(f"Could not write output file {output_path}: {exc}")

    print()
    print("Glyph filtering complete")
    print("------------------------")
    print(f"Input:                 {input_path}")
    print(f"Output:                {output_path}")
    print(f"Input codepoints:      {stats['input_codepoints']:,}")
    print(f"Unique kept glyphs:    {stats['kept']:,}")
    print(f"Duplicates removed:    {stats['duplicate']:,}")
    print(f"Controls/format:       {stats['control_or_format']:,}")
    print(f"Other scripts/symbols: {stats['not_allowed_script_or_symbol']:,}")
    print(f"Traditional variants:   {stats['traditional']:,}")
    print(f"Rare CJK removed:       {stats['rare_cjk']:,}")
    print(f"CJK Zipf threshold:     {cjk_min_zipf}")
    print()


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Remove rare/obsolete/irrelevant glyphs from a Chinese font glyph inventory."
    )

    parser.add_argument(
        "input",
        type=Path,
        help="Input TXT containing the extracted glyphs.",
    )

    parser.add_argument(
        "output",
        type=Path,
        help="Output TXT containing the filtered glyph inventory.",
    )

    parser.add_argument(
        "--cjk-min-zipf",
        type=float,
        default=DEFAULT_CJK_MIN_ZIPF,
        help=(
            "Minimum Chinese character frequency. "
            "Default: %(default)s. "
            "Lower = keep more rare Chinese characters."
        ),
    )

    parser.add_argument(
        "--keep-file",
        type=Path,
        default=None,
        help=(
            "Optional TXT containing characters that must ALWAYS be kept, "
            "regardless of OpenCC/frequency filtering."
        ),
    )

    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Reserved for future detailed diagnostics.",
    )

    args = parser.parse_args()

    if not args.input.exists():
        print(f"Error: input file does not exist: {args.input}", file=sys.stderr)
        return 1

    if args.cjk_min_zipf < 0:
        print("Error: --cjk-min-zipf cannot be negative.", file=sys.stderr)
        return 1

    filter_glyphs(
        input_path=args.input,
        output_path=args.output,
        cjk_min_zipf=args.cjk_min_zipf,
        keep_file=args.keep_file,
        verbose=args.verbose,
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())