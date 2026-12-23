"""隔离安装测试，不在桌面创建快捷方式，不操作游戏。"""
from pathlib import Path
import subprocess,sys,time,uuid
import win32gui as gui,win32process
base=Path(__file__).resolve().parents[1]
target=base/"build"/("安装测试-"+uuid.uuid4().hex[:8])
setup=base/"release"/"Coffee-Setup-1.1.0.exe"
subprocess.run([str(setup),"/S","/D="+str(target)],check=True,timeout=120)
exe=target/"Coffee.exe"
assert exe.is_file()
print("Installed",target)
subprocess.run([sys.executable,str(base/"tests"/"check_exe.py"),str(exe)],check=True,timeout=65)
proc=subprocess.Popen([str(exe)],cwd=target)
windows=[]
def visit(h,_):
    if gui.IsWindowVisible(h) and win32process.GetWindowThreadProcessId(h)[1]==proc.pid and gui.GetWindowText(h)=="异环助手":
        windows.append(h)
for _ in range(80):
    gui.EnumWindows(visit,None)
    if windows:
        break
    time.sleep(.25)
assert windows,"No main window"
print("Opened GUI")
gui.PostMessage(windows[0],16,0,0)
assert proc.wait(10)==0
subprocess.run([str(target/"Uninstall.exe"),"/S"],check=True,timeout=20)
for _ in range(100):
    if not target.exists():
        break
    time.sleep(.2)
assert not target.exists(),target
print("Uninstalled OK")

