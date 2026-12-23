from pathlib import Path
import subprocess,sys,time
import win32gui as gui,win32process
p=subprocess.Popen([str(Path(sys.argv[1]).resolve()),'--check'])
def check(h,_):
    if win32process.GetWindowThreadProcessId(h)[1]!=p.pid or not gui.IsWindowVisible(h):
        return
    print("window",gui.GetWindowText(h),flush=True)
    gui.EnumChildWindows(h,lambda c,_:print(gui.GetWindowText(c)[:2000],flush=True),None)
    if gui.GetClassName(h)=="#32770":
        gui.PostMessage(h,16,0,0)
for i in range(60):
    if p.poll() is not None:
        print("exit",p.returncode,"after",i,"s")
        sys.exit(p.returncode)
    gui.EnumWindows(check,None)
    time.sleep(1)
raise TimeoutError("model check took over 60s")

