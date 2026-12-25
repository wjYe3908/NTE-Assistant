"""只在 Tk 主线程操作的游戏日志层。"""
from collections import deque
import tkinter as tk
import win32api as api
import win32con as con
import win32gui as gui


class LogOverlay:
    def __init__(self, root):
        self.root = root
        self.lines = deque(maxlen=4)
        self.timer = None
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-alpha",0.0)
        self.win.geometry("1x1+0+0")
        self.win.configure(bg="#182331")
        self.head = tk.Label(self.win,bg="#182331",fg="#a8c7fa",anchor="w")
        self.head.pack(fill="x",padx=12,pady=(6,2))
        self.body = tk.Label(self.win,bg="#182331",fg="#f1f5fb",anchor="nw",justify="left")
        self.body.pack(fill="both",expand=True,padx=12,pady=(0,7))
        self.win.update_idletasks()
        self.hwnd = gui.GetParent(self.win.winfo_id())
        style = gui.GetWindowLong(self.hwnd,con.GWL_EXSTYLE)
        gui.SetWindowLong(self.hwnd,con.GWL_EXSTYLE,style | con.WS_EX_LAYERED |
                          con.WS_EX_TRANSPARENT | con.WS_EX_NOACTIVATE | con.WS_EX_TOOLWINDOW)

    def begin(self, preview,title="咖啡店营业"):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
        self.hide()
        self.lines.clear()
        self.body.config(text="")
        self.head.config(text=("识别预览" if preview else title)+"     ·     F8 停止")

    def show(self, rect):
        x,y,w,h = rect
        monitor=api.MonitorFromRect((x,y,x+w,y+h),con.MONITOR_DEFAULTTONEAREST)
        left,top,right,bottom=api.GetMonitorInfo(monitor)["Work"]
        margin=max(10,round(h*.012))
        width=min(right-left-2*margin,max(400,round(w*.285)))
        height=max(120,round(h*.145))
        font=("Microsoft YaHei UI",-max(12,min(20,round(h*.018)-2)))
        self.head.config(font=(*font,"bold"))
        self.body.config(font=font,wraplength=width-24)
        self.win.attributes("-topmost",True,"-alpha",.85)
        gui.SetWindowPos(self.hwnd,con.HWND_TOPMOST,left+margin,bottom-height-margin,
                         width,height,con.SWP_NOACTIVATE | con.SWP_SHOWWINDOW)

    def append(self,msg):
        self.lines.append(msg)
        self.body.config(text="\n".join(self.lines))

    def finish(self):
        self.head.config(text="异环助手   ·   已停止")
        self.timer = self.root.after(4000,self.hide)

    def hide(self):
        self.timer = None
        self.win.attributes("-topmost",False,"-alpha",0.0)
        gui.SetWindowPos(self.hwnd,con.HWND_NOTOPMOST,0,0,1,1,con.SWP_NOACTIVATE)

