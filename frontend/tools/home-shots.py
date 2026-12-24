"""Turns the pictures of real labs into the home page's rotating lab screenshots.

    LABBOX_SHOTS=/some/new/folder npm run test:labs -- home-shots.spec.ts
    backend/.venv/bin/python frontend/tools/home-shots.py /some/new/folder

The first command (e2e-labs/home-shots.spec.ts) takes one <name>.png and <name>.json (caption, alt text) per lab. This one
writes frontend/public/images/labs/<name>.webp (1920x1152) and frontend/src/homeShots.json, and removes pictures that are
no longer in the list, so that the home page never shows a lab of the past.
"""

import json
import sys
from pathlib import Path

from PIL import Image

src = Path(sys.argv[1])
root = Path(__file__).resolve().parent.parent
out = root / "public" / "images" / "labs"
out.mkdir(parents=True, exist_ok=True)
shots = []
for f in sorted(src.glob("*.json")):
    m = json.loads(f.read_text())
    img = Image.open(src / m["file"]).convert("RGB").resize((1920, 1152), Image.LANCZOS)
    img.save(out / f"{f.stem}.webp", quality=84, method=6)
    shots.append({"src": f"/images/labs/{f.stem}.webp", "caption": m["caption"], "alt": m["alt"]})
if not shots:
    sys.exit(f"no pictures in {src}")
(root / "src" / "homeShots.json").write_text(json.dumps(shots, indent=2, ensure_ascii=False) + "\n")
gone = [p for p in out.glob("*.webp") if f"/images/labs/{p.name}" not in {s["src"] for s in shots}]
for p in gone:
    p.unlink()
print(f"{len(shots)} pictures, {sum(p.stat().st_size for p in out.glob('*.webp')) // 1024} KB; {len(gone)} old ones removed")
