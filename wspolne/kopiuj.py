"""Kopiuje wspólne pliki do aplikacji. umbrelOS widzi tylko folder danej aplikacji, więc każda musi mieć własną kopię.
   python wspolne/kopiuj.py           kopiuje
   python wspolne/kopiuj.py --check   tylko sprawdza, czy kopie są aktualne"""
import filecmp, shutil, sys
from pathlib import Path

HERE = Path(__file__).parent
ROOT = HERE.parent
UI = ["static/ui.css", "static/ui.js"]
APPS = {"moje-tankuj/hooks/tankuj": UI,
        "moje-domowy-sejf/hooks/sejf": [*UI, "rdzen.py"],
        "moje-lowca-cen/hooks/lowca": [*UI, "rdzen.py"]}

old = []
for app, files in APPS.items():
    for f in files:
        src, dst = HERE / Path(f).name, ROOT / app / f
        if dst.exists() and filecmp.cmp(src, dst, shallow=False):
            continue
        old.append(str(dst.relative_to(ROOT)))
        if "--check" not in sys.argv:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
print("\n".join(old) or "Wszystko aktualne")
sys.exit(bool(old) if "--check" in sys.argv else 0)
