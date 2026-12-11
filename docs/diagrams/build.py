"""
build.py -- builds kismetforge-architecture.drawio (one page for each file in src/) and one PNG for each page.
Uses the aflow skill and draw.io, which are both local. Nothing goes online.
Paths: set DRAWIO_EXE and AFLOW_PY in the environment to override the defaults below.
To change a diagram: edit its JSON file, run this, look at every PNG, and add a line to DIAGRAM-CHANGELOG.md.
Usage: python -X utf8 docs/diagrams/build.py
"""
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
AFLOW = Path(os.environ.get("AFLOW_PY") or Path.home() / ".claude" / "skills" / "aflow" / "scripts" / "aflow.py")
DRAWIO = Path(os.environ.get("DRAWIO_EXE") or r"C:\Program Files\draw.io\draw.io.exe")
OUT = HERE / "kismetforge-architecture.drawio"
NAMES = {"1-components": "Components", "2-logical-flow": "Logical flow", "3-physical-deployment": "Physical deployment"}


def run(*command):
    done = subprocess.run([str(part) for part in command], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=180)
    if done.returncode:
        raise SystemExit("[ERROR] %s\n%s%s" % (command, done.stdout, done.stderr))
    return done.stdout + done.stderr


def own_ids(page, number):
    """Every page uses the same ids ("edge0", "title"), but they must be unique in the whole file. 0 and 1 are draw.io's own."""
    for element in page.iter():
        for name in ("id", "parent", "source", "target"):
            if element is not page and element.get(name) not in (None, "0", "1"):
                element.set(name, "p%d-%s" % (number, element.get(name)))


def main():
    sources = sorted((HERE / "src").glob("*.json"))
    if not sources:
        raise SystemExit("[ERROR] no JSON files in src/")
    book = ET.Element("mxfile", {"host": "aflow"})
    with tempfile.TemporaryDirectory() as folder:
        for source in sources:
            page = Path(folder) / (source.stem + ".drawio")
            print(run(sys.executable, "-X", "utf8", AFLOW, "build", source, "-o", page, "--palette", "pastel").strip())
            diagrams = ET.parse(page).getroot().findall("diagram")
            if len(diagrams) != 1:
                raise SystemExit("[ERROR] %s made %d pages, expected 1" % (source.name, len(diagrams)))
            own_ids(diagrams[0], len(book) + 1)
            diagrams[0].set("id", source.stem)
            diagrams[0].set("name", NAMES.get(source.stem, source.stem))
            book.append(diagrams[0])
    ET.ElementTree(book).write(OUT, encoding="utf-8", xml_declaration=True)
    for number, source in enumerate(sources, 1):
        png = HERE / (source.stem + ".png")
        png.unlink(missing_ok=True)
        run(DRAWIO, "--export", "--format", "png", "--scale", "2", "--border", "20", "--page-index", number,
            "--output", png, OUT)
        if not png.exists():
            raise SystemExit("[ERROR] draw.io did not make %s" % png.name)
        print("wrote %s (%d KB)" % (png.name, png.stat().st_size // 1024))


if __name__ == "__main__":
    main()
