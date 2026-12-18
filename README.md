# KAT (Paged) — Python OSC App & Atlas Tools

OSC client and font/emoji atlas builder for the paged fork of [KillFrenzy Avatar Text](https://github.com/killfrenzy96/KillFrenzyAvatarText) (Unity package lives in `KAT_unity/KAT/`).

## Quickstart

1. Install Python dependencies:

   ```bash
   pip install -r requirements.txt
   ```

2. Build a glyph atlas from a font:

   ```bash
   python3 font2atlas.py your_font.ttf
   ```

   Add emoji with `--emoji "😭😂❤️"` or a folder of PNGs with `--emoji-dir path/to/emoji`.
3. In Unity, import `KAT_unity/KAT`, run **Tools > KAT > KAT Paged > Build Glyph Array + Material** on the generated `atlas/` folder, and run **Tools > KAT > Install KAT** on your avatar.
   See `KAT_unity/KAT/README.md` for Unity options, parameter budgets, and what the installer touches.
4. Enable OSC in VRChat, then launch the GUI or CLI:

   ```bash
   python3 KatOscApp.pyw
   # or CLI
   python3 katosc.py --charset atlas/charset.json
   ```

## What the tools do

- **`KatOscApp.pyw`** — desktop GUI wrapper around `katosc.py` for typing and sending text to your avatar.
- **`katosc.py`** — CLI OSC sender. Auto-detects the avatar's `KAT_CharSync` count and page format from VRChat's OSC readback.
- **`font2atlas.py`** — one-command wrapper that builds `charset.json` and the `atlas/` SDF pages (plus optional colour emoji pages).
- **`slice_emoji_image.py`** — slices a picture into a grid of emoji blocks so you can display an image across the KAT board.
- **`osc_proxy.py`** — local OSC forwarder/logger for inspecting KAT traffic (listens on `9002`, forwards to `9000`, optional `--rx` for return traffic on `9001` → `9003`).

## Common flags

### `katosc.py`

- `--charset FILE` — path to `charset.json`
- `--page-format 2|3|auto` — usually left on `auto`
- `--sync-params N|auto` — usually left on `auto`
- `--keep-time SECONDS` — auto-clear delay after text finishes sending
- `--chatbox` — mirror text to the VRChat chatbox too
- `--osc-ip`, `--osc-port` (default `9000`), `--listen-port` (default `9001`)

### `font2atlas.py`

- `--protocol 2|3` — Format 2 (default, up to 14 wide pages) or Format 3 (up to 253 wide pages)
- `--emoji "..."` — emoji characters to include
- `--emoji-dir DIR` — folder of custom emoji images (filename = shortcode, e.g. `sob.png` → `:sob:`)
- `--symbols auto|on|off` — include symbol glyphs

### `slice_emoji_image.py`

- `python3 slice_emoji_image.py image.png --preview` — slices an image to fit the board (defaults: `--aspect 3.0 --row-length 32 --rows 4 --cell 64 --fit pad`).

## How it works (quick version)

VRChat OSC receives quantized 8-bit float parameters (`KAT_Pointer`, `KAT_CharSync*`, `KAT_PageSync*`). `katosc.py` encodes your string against `charset.json`, groups it into chunks matching the avatar's sync width, and only sends groups that changed (plus periodic resyncs so late joiners catch up). It reads back the avatar's existing parameters on connect to figure out Format 2 vs Format 3 automatically.

---

## Technical details & notes

### Files in the repo root

| File | Role |
| --- | --- |
| `protocol.json` | Single source of truth for text length (128), grid (32×4), sync sizes, and page formats |
| `kat_protocol.py` | Python constants loaded from `protocol.json` |
| `kat_codec.py` | Encodes/decodes `(slot, page)` values into VRChat's quantized float range (`k/127`, `k ∈ -127..127`) |
| `kat_emoji.py` | Emoji image loading, deduplication, and plane-15 PUA key mapping |
| `kat_app.py` | Shared app controller used by `KatOscApp.pyw` and `katosc.py` |
| `build_charset.py` | Advanced charset builder (`--freq`, `--corpus`, `--pattern`, `--count`, `--extra`, `--punct`, `--narrow`, `--symbols-font`) |
| `filter_charset.py` | Filters extracted glyph lists by Zipf frequency / keep-file |
| `font2charset.py` | Extracts characters supported by a font |
| `build_atlas.py` | Advanced atlas generator (`--font`, `--font-index`, `--narrow-font`, `--cell`, `--spread`, `--supersample`, `--color-cell`, `--emoji-padding`, `--strict`) |
| `preview_layout.py` | Renders a quick layout preview matching the shader's quantisation and speech-bubble geometry |
| `update_generated.py` | Helper for refreshing generated files |
| `validate_protocol.py` | Checks that `KAT_Settings.cs`, `KF_AvatarTextShaderPaged.shader`, and `shader_template.txt` match `protocol.json` |
| `sanity_check.py` / `test_emoji.py` | Local sanity and emoji tests |

### Validation & shader generation

If you change `protocol.json` or `KAT_unity/KAT/tools/shader_template.txt`:

```bash
python3 KAT_unity/KAT/tools/gen_shader.py
python3 validate_protocol.py
```

`gen_shader.py` regenerates `KAT_unity/KAT/Shaders/KF_AvatarTextShaderPaged.shader` and resets any leftover `_DebugFill*` values in `.mat` files to `0`.
