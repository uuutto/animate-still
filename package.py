"""Build the public workshop ZIP and prompt data with the Python standard library."""
from pathlib import Path
import json
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "docs"
FILES = (
    "先读我.md", "通用提示词.txt", "requirements.txt",
    "animate-still/SKILL.md", "animate-still/agents/openai.yaml",
    "animate-still/scripts/check_loop.py",
    "animate-still/references/long-hair.md",
    "animate-still/scripts/split_layers.py", "animate-still/scripts/hair_motion.py",
    "animate-still/scripts/mesh_motion.mjs", "animate-still/scripts/hybrid.py",
    "harbor/harbor.png", "harbor/运动范围.png", "harbor/render.py",
)


def main():
    out = DOCS / "downloads" / "animate-still.zip"
    out.parent.mkdir(exist_ok=True)
    with ZipFile(out, "w") as archive:
        for name in FILES:
            entry = ZipInfo(name)
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, (ROOT / name).read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(out) as archive:
        for name in FILES:
            if archive.read(name) != (ROOT / name).read_bytes():
                raise ValueError(name)
    (DOCS / "assets" / "mask.png").write_bytes((ROOT / "harbor" / "运动范围.png").read_bytes())
    prompt = (ROOT / "通用提示词.txt").read_text(encoding="utf-8").strip()
    data = f"const standard={json.dumps(prompt, ensure_ascii=False)};\nconst packMB={out.stat().st_size/1e6:.1f};\n"
    (DOCS / "content.js").write_text(data, encoding="utf-8", newline="\n")
    print(f"{out.name} · {len(FILES)} files · {out.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
