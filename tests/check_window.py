"""Exercise only the test application's Tk and Shell surfaces using disposable prefs."""
from pathlib import Path
import sys,tempfile,time
from unittest.mock import patch
import tkinter as tk
from PIL import Image
import win32gui as gui
import win32con as con

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import main
from tray import Tray,CALLBACK
from plans import Preferences
from appearance import Backdrop


def children(w):
    for c in w.winfo_children():
        yield c
        yield from children(c)


def inspect(root):
    errors=[]
    root.report_callback_exception=lambda t,e,tb:errors.append((e,tb))
    def pump(ms=130):
        stop=time.monotonic()+ms/1000
        while time.monotonic()<stop:
            root.update()
            time.sleep(.01)
        if errors:
            raise errors[0][0].with_traceback(errors[0][1])
    def item(cls,name):
        return next(w for w in children(root) if isinstance(w,cls) and w.winfo_ismapped() and w.cget("text")==name)
    def show(name):
        item(tk.Label,name).event_generate("<Button-1>")
        pump()
    pump()
    for group,child in [("全自动","定时运行"),("辅助工具","咖啡店")]:
        show(group)
        assert group in Preferences().collapsed
        assert not any(isinstance(w,tk.Label) and w.cget("text")==child and w.winfo_ismapped() for w in children(root))
        show(group)
        assert group not in Preferences().collapsed and item(tk.Label,child)
    show("设置")
    switch=item(tk.Label,"关闭时最小化到系统托盘")
    next(w for w in switch.master.winfo_children() if isinstance(w,tk.Canvas)).event_generate("<Button-1>")
    assert Preferences().tray
    item(tk.Button,"设置背景").invoke()
    pump()
    path=Path(folder)/"临时.png"
    Image.new("RGB",(100,200),"#227788").save(path)
    with patch("appearance.filedialog.askopenfilename",return_value=str(path)):
        item(tk.Button,"选择图片").invoke()
    item(tk.Button,"旋转 90°").invoke()
    item(tk.Button,"应用背景").invoke()
    pump()
    assert Preferences().wallpaper.rotation==90 and backdrop.layers
    root.geometry("%dx%d"%root.minsize())
    pump()
    for name in ("启动","每日任务","实时触发","快速运行","独立任务","任务计划","定时运行","咖啡店",
                 "自定义录制","悬浮小窗","快捷键","通知设置","运行日志","设置","每日任务"):
        show(name)
        assert backdrop.key[0]==(root.winfo_width(),root.winfo_height())
    for name in ("硬币记导航","进入副本","战斗与领奖","完成后"):
        item(tk.Label,name).event_generate("<Button-1>")
        pump()
    show("设置")
    item(tk.Button,"清除").invoke()
    pump()
    assert not backdrop.layers and not backdrop.labels and not Preferences().wallpaper.path
    root.tk.call(root.protocol("WM_DELETE_WINDOW"))
    pump()
    assert root.state()=="withdrawn" and tray.channel.tray
    gui.PostMessage(tray.hwnd,CALLBACK,1,con.WM_LBUTTONUP)
    pump(320)
    assert root.winfo_ismapped() and not tray.channel.tray
    tray.hide()
    pump()
    with patch("tray.gui.TrackPopupMenu",return_value=3) as menu,patch("tray.gui.SetForegroundWindow"):
        gui.PostMessage(tray.hwnd,CALLBACK,1,con.WM_RBUTTONUP)
        pump(320)
    menu.assert_called_once()
    assert root.winfo_ismapped() and not tray.channel.tray
    tray.hide()
    pump()
    tray.exit()
    assert not tray.hwnd and not tray.channel.tray and not errors
    print("Wallpaper, resize, navigation, native tray restore and cleanup OK")


if __name__=="__main__":
    def make_tray(*args):
        global tray
        tray=Tray(*args)
        return tray
    def make_bg(*args):
        global backdrop
        backdrop=Backdrop(*args)
        return backdrop
    with tempfile.TemporaryDirectory() as folder,patch("plans.ROOT",Path(folder)),patch("daily.ROOT",Path(folder)),\
          patch.object(main,"Tray",make_tray),patch.object(main,"Backdrop",make_bg),\
          patch.object(main,"find_game",side_effect=main.Stopped),patch.object(tk.Tk,"mainloop",inspect):
        main.main()
