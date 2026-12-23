from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
"""短暂显示测试日志层，检查原生窗口属性，不操作游戏。"""
import tkinter as tk
from runtime import api,gui,key,find_game,Stopped
from overlay import LogOverlay

def test_overlay():
    root=tk.Tk()
    root.withdraw()
    overlay=LogOverlay(root)
    root.update()
    before=gui.GetForegroundWindow()
    overlay.begin(True)
    overlay.show((0,0,2048,1152))
    for s in ("正在加载识别模型…","已绑定 2048×1152，F8 停止","预览 · 关卡  数值 622","置顶日志测试"):
        overlay.append(s)
    root.update()
    hwnd=overlay.hwnd
    x,y,r,b=gui.GetWindowRect(hwnd)
    style=gui.GetWindowLong(hwnd,key.GWL_EXSTYLE)
    print((x,y,r,b),hex(style),overlay.body.winfo_height(),overlay.body.winfo_reqheight())
    work=api.GetMonitorInfo(api.MonitorFromWindow(hwnd))["Work"]
    assert gui.IsWindowVisible(hwnd) and x==work[0]+14 and b==work[3]-14
    assert overlay.body.cget("font").endswith("-19")
    for flag in (key.WS_EX_TRANSPARENT,key.WS_EX_NOACTIVATE,key.WS_EX_TOPMOST,key.WS_EX_LAYERED):
        assert style & flag
    assert gui.GetForegroundWindow()==before
    assert gui.WindowFromPoint((x+50,y+50))!=hwnd
    assert overlay.body.winfo_height()>=overlay.body.winfo_reqheight()
    overlay.finish()
    overlay.begin(False)
    overlay.show((0,0,1280,720))
    root.update()
    print(gui.GetWindowRect(hwnd))
    assert gui.GetWindowRect(hwnd)==(work[0]+10,work[3]-130,work[0]+410,work[3]-10)
    overlay.hide()
    root.update()
    assert overlay.win.attributes("-alpha")==0
    root.destroy()

if __name__=="__main__":
    try:
        print("Game HWND",find_game())
    except Stopped as exc:
        print(exc)
    test_overlay()
    print("OK")

