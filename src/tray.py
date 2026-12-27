"""Opt-in close to notification area. Native callbacks only enqueue actions."""
from collections import deque
import win32gui as gui
import win32api as api
import win32con as con

CALLBACK=con.WM_APP+51


class Tray:
    def __init__(self,root,channel,exit_app,stop,switch,log):
        self.root=root
        self.channel=channel
        self.exit=exit_app
        self.stop=stop
        self.switch=switch
        self.log=log
        self.events=deque(maxlen=12)
        self.hwnd=self.timer=None
        self.wc=None
        root.bind("<Destroy>",self.on_destroy,add="+")
        root.bind("<Map>",self.mapped,add="+")

    def on_destroy(self,event):
        if event.widget is self.root:
            self.remove()
            if self.hwnd:
                gui.DestroyWindow(self.hwnd)
                self.hwnd=None
            if self.wc:
                gui.UnregisterClass(self.wc.lpszClassName,self.wc.hInstance)
                self.wc=None

    def mapped(self,event):
        if event.widget is self.root and self.channel.tray:
            self.remove()

    def receive(self,hwnd,msg,ident,param):
        if msg==CALLBACK and ident==1:
            if param==con.WM_LBUTTONUP:
                self.events.append("restore")
            elif param==con.WM_RBUTTONUP:
                self.events.append("menu")
        elif msg==self.restarted:
            self.events.append("restarted")
        return 0

    def register(self):
        if not self.wc:
            self.restarted=gui.RegisterWindowMessage("TaskbarCreated")
            wc=gui.WNDCLASS()
            wc.hInstance=api.GetModuleHandle(None)
            wc.lpszClassName="NTEAssistantTray"+str(id(self))
            wc.lpfnWndProc={CALLBACK:self.receive,self.restarted:self.receive}
            gui.RegisterClass(wc)
            self.wc=wc
        if not self.hwnd:
            self.hwnd=gui.CreateWindow(self.wc.lpszClassName,"",0,0,0,0,0,0,0,self.wc.hInstance,None)
        icon=gui.LoadImage(0,str(self.channel.icon),con.IMAGE_ICON,16,16,con.LR_LOADFROMFILE)
        try:
            flags=gui.NIF_ICON|gui.NIF_MESSAGE|gui.NIF_TIP
            gui.Shell_NotifyIcon(gui.NIM_ADD,(self.hwnd,1,flags,CALLBACK,icon,"异环助手 · 单击恢复，右键菜单"))
            self.channel.tray=(self.hwnd,1)
        finally:
            gui.DestroyIcon(icon)

    def hide(self):
        if self.channel.tray:
            return
        self.channel.close()
        try:
            self.register()
        except (OSError,gui.error) as exc:
            self.log("无法创建托盘图标，已保留助手窗口 · "+str(exc))
            return
        self.root.withdraw()
        self.timer=self.root.after(80,self.drain)

    def remove(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer=None
        self.events.clear()
        if self.channel.tray:
            try:
                gui.Shell_NotifyIcon(gui.NIM_DELETE,self.channel.tray)
            except gui.error:
                pass
            self.channel.tray=None

    def restore(self):
        self.remove()
        self.root.deiconify()
        self.root.lift()

    def popup(self):
        menu=gui.CreatePopupMenu()
        try:
            for i,text in enumerate(("显示异环助手","悬浮小窗","运行日志","停止任务    F8","退出助手"),1):
                if i==5:
                    gui.AppendMenu(menu,con.MF_SEPARATOR,0,"")
                gui.AppendMenu(menu,con.MF_STRING,i,text)
            gui.SetForegroundWindow(self.hwnd)
            x,y=gui.GetCursorPos()
            result=gui.TrackPopupMenu(menu,con.TPM_RETURNCMD|con.TPM_RIGHTBUTTON,x,y,0,self.hwnd,None)
            gui.PostMessage(self.hwnd,con.WM_NULL,0,0)
            return result
        finally:
            gui.DestroyMenu(menu)

    def drain(self):
        self.timer=self.root.after(80,self.drain)
        if not self.events:
            return
        action=self.events.popleft()
        try:
            if action=="restarted":
                self.register()
                return
            choice=self.popup() if action=="menu" else 1
            if choice==5:
                self.exit()
            elif choice==4:
                self.stop()
            elif choice:
                self.restore()
                if choice in (2,3):
                    self.switch("悬浮小窗" if choice==2 else "运行日志")
        except (gui.error,OSError,TypeError) as exc:
            self.log("托盘操作失败，恢复助手窗口 · "+str(exc))
            self.restore()
