"""Check the staging installer in a unique private folder, without launching the dashboard."""
from pathlib import Path
import hashlib
import re
import subprocess
import sys
import time
import uuid

base = Path(__file__).resolve().parents[1]
script = (base / "packaging/setup.nsi").read_text("utf-8-sig")
name = re.search(r'OutFile .*?(Coffee-Setup-[0-9.]+-preview[.]exe)"', script)[1]
setup = base / "build" / name
target = base / "build" / ("安装校验-" + uuid.uuid4().hex)
source = base / "build/dist/Coffee"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").digest()


if __name__=="__main__":
    target.mkdir()
    subprocess.run([str(setup),"/S","/D="+str(target)],check=True,timeout=120)
    files = [p for p in source.rglob("*") if p.is_file()]
    for path in files:
        if digest(path)!=digest(target/path.relative_to(source)):
            raise RuntimeError("Installed file mismatch: "+str(path))
    print("Verified files:",len(files),flush=True)
    subprocess.run([sys.executable,str(base/"tests/check_exe.py"),str(target/"Coffee.exe")],
                   check=True,timeout=70)
    subprocess.run([str(target/"Uninstall.exe"),"/S"],check=True,timeout=30)
    for _ in range(100):
        if not target.exists():
            break
        time.sleep(.2)
    if target.exists():
        raise RuntimeError("Uninstall incomplete: "+str(target))
    print("Isolated uninstall OK")
