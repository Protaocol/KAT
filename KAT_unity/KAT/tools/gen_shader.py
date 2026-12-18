"""Regenerate ../Shaders/KF_AvatarTextShaderPaged.shader from shader_template.txt and reset _DebugFill* in .mat files."""
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
try:
    from kat_protocol import TEXT_LENGTH  # noqa: E402
except ImportError:
    TEXT_LENGTH = 128

NCH = TEXT_LENGTH
NPG = TEXT_LENGTH // 2          # format 2: one _Page per pair of slots
NPG3 = TEXT_LENGTH              # format 3: one _Page per slot

props = "\n".join(f'\t\t[HideInInspector] _Char{i}("Character {i}", Float) = 0' for i in range(NCH))
props += "\n" + "\n".join(f'\t\t[HideInInspector] _Page{j}("Page {j} (pair in format 2, slot in format 3)", Float) = 0' for j in range(NPG3))
LANES = "xyzw"


def alias(name, index, base_register):
    return f"\t\t\tfloat {name}{index} : packoffset(c{base_register + index // 4}.{LANES[index % 4]});"


PAGE_BASE_REGISTER = NCH // 4
decl = "\n".join(alias("_Char", i, 0) for i in range(NCH))
# First NPG lanes are shared; format 3 appends registers without shifting format 2
decl += "\n" + "\n".join(alias("_Page", j, PAGE_BASE_REGISTER) for j in range(NPG))
decl += "\n#ifdef KAT_PAGE_FORMAT_3\n" + "\n".join(alias("_Page", j, PAGE_BASE_REGISTER) for j in range(NPG, NPG3)) + "\n#endif"


def summ(prefix, n, per=8):
    rows = ["\t\t\t" + " + ".join(f"{prefix}{i}" for i in range(r, min(r + per, n))) for r in range(0, n, per)]
    return " +\n".join(rows)


tpl = (HERE / "shader_template.txt").read_text(encoding="utf-8")
dest = HERE.parent / "Shaders" / "KF_AvatarTextShaderPaged.shader"


def render() -> str:
    return (tpl.replace("@@PROPS@@", props).replace("@@DECL@@", decl)
            .replace("@@SUM_CHARS@@", summ("_Char", NCH)).replace("@@SUM_PAGES2@@", summ("_Page", NPG))
            .replace("@@SUM_PAGES3@@", summ("_Page", NPG3)))


def check() -> bool:
    current = dest.read_text(encoding="utf-8") if dest.exists() else ""
    if current.replace("\r\n", "\n") != render().replace("\r\n", "\n"):
        print(f"{dest} is out of date -- run: python tools/gen_shader.py")
        return False
    print("shader is up to date")
    return True


def regenerate() -> None:
    out = render()
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(out, encoding="utf-8")
    print(f"wrote {dest} ({len(out.splitlines())} lines)")
    # Debug fields in material YAML: _DebugFillEnabled / _DebugFillPage / _DebugFillSlot / _DebugFillColumns / _DebugFillRows
    DEBUG_FLOAT = re.compile(r"(- _DebugFill(?:Enabled|Page|Slot|Columns|Rows): )[^\r\n]+")
    for mat in sorted(HERE.parent.rglob("*.mat")):
        text = mat.read_bytes().decode("utf-8")
        fixed = DEBUG_FLOAT.sub(r"\g<1>0", text)
        if fixed != text:
            mat.write_bytes(fixed.encode("utf-8"))
            print(f"reset debug fields in {mat.relative_to(HERE.parent)}")


if __name__ == "__main__":
    if "--check" in sys.argv:
        sys.exit(0 if check() else 1)
    regenerate()
