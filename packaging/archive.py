"""Bundle exactly the installer and illustrated preview documentation."""
from pathlib import Path
from zipfile import ZipFile
import re

root = Path(__file__).resolve().parents[1]
docs = root / "docs"
script = (root / "packaging/setup.nsi").read_text("utf-8-sig")
filename = re.search(r'OutFile .*?(Coffee-Setup-[0-9.]+-preview[.]exe)"', script)[1]
installer = root / "build" / filename
output = root / "release" / filename
guide = docs / "daily.md"
body = guide.read_text("utf8")
if filename not in body or installer.read_bytes()[:2] != b"MZ":
    raise ValueError("Installer and documentation must match")
files = {filename: installer, "使用说明.md": guide, "功能对照.md": docs / "feature-map.md"}
for name in re.findall(r"!\[.*?\]\((.*?)\)", body):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+[.]png", name):
        raise ValueError("Expected a local PNG reference")
    files[name] = docs / name
archive = output.with_suffix(".zip")
temp = archive.with_suffix(".zip.tmp")
with ZipFile(temp, "w") as out:
    for name, path in files.items():
        out.write(path, name)
with ZipFile(temp) as check:
    if check.testzip() or any(check.read(n) != p.read_bytes() for n, p in files.items()):
        raise ValueError("Archive verification failed")
installer.replace(output)
temp.replace(archive)
print(archive.name, len(files), archive.stat().st_size)
