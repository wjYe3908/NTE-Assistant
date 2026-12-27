"""只在 Tk 主线程操作的游戏日志层。"""
from collections import deque
from dataclasses import replace
from time import monotonic
import tkinter as tk
from tkinter import font as tkfont
import win32api as api
import win32con as con
import win32gui as gui
from plans import Display


def bounds(rect,work,settings):
    x,y,w,h=rect
    left,top,right,bottom=work
    if settings.dock:
        area=(max(left,x),max(top,y),min(right,x+w),min(bottom,y+h))
        if area[2]-area[0]>=320 and area[3]-area[1]>=160:
            left,top,right,bottom=area
    return left,top,right,bottom


def encode_layout(box,area):
    left,top,right,bottom=area
    x,y,w,h=box
    def ratio(pos,start,stop):
        return round((pos-start)*10000/(stop-start))
    a,b=ratio(x,left,right),ratio(y,top,bottom)
    return a,b,ratio(x+w,left,right)-a,ratio(y+h,top,bottom)-b


def drag_box(box,area,edge,dx,dy):
    x,y,w,h=box
    left,top,right,bottom=area
    mw,mh=min(300,right-left),min(110,bottom-top)
    if not edge:
        return min(right-w,max(left,x+dx)),min(bottom-h,max(top,y+dy)),w,h
    r,b=x+w,y+h
    if "w" in edge:
        x=max(left,min(r-mw,x+dx))
    if "e" in edge:
        r=min(right,max(x+mw,r+dx))
    if "n" in edge:
        y=max(top,min(b-mh,y+dy))
    if "s" in edge:
        b=min(bottom,max(y+mh,b+dy))
    return x,y,r-x,b-y


def placement(rect,work,settings):
    x,y,w,h=rect
    left,top,right,bottom=area=bounds(rect,work,settings)
    margin=max(10,round(h*.012))
    size=settings.size or max(12,min(20,round(h*.018)-2))
    if settings.layout:
        a,b,c,d=settings.layout
        width=min(right-left,max(300,round(c*(right-left)/10000)))
        height=min(bottom-top,max(110,round(d*(bottom-top)/10000)))
        x=left+round(a*(right-left)/10000)
        y=top+round(b*(bottom-top)/10000)
        return (*drag_box((x,y,width,height),area,"",0,0),size)
    width=min(right-left-2*margin,max(400,round(w*.285),size*26))
    lines=settings.rows+1+int(settings.elapsed or settings.resolution or settings.stage)
    height=min(bottom-top-2*margin,max(120,round(h*.145),(size+7)*lines+20))
    x=left+margin if "左" in settings.corner else right-width-margin
    y=top+margin if "上" in settings.corner else bottom-height-margin
    return x,y,width,height,size


SAMPLES=("准备就绪","已绑定游戏窗口","检查活跃度","活跃奖励已领完","核对本性像素","示例 · 等待舞台交互")


def fit_line(text,width,measure):
    text=" ".join(text.splitlines())
    if measure(text)<=width:
        return text
    lo,hi=0,len(text)
    while lo<hi:
        mid=(lo+hi+1)//2
        if measure(text[:mid]+"…")<=width:
            lo=mid
        else:
            hi=mid-1
    return text[:lo]+"…"


class LayoutEditor:
    """Only this example window receives mouse events. The real overlay stays transparent."""
    def __init__(self,overlay,rect,settings,commit):
        self.overlay=overlay
        self.commit=commit
        x,y,w,h=rect
        monitor=api.MonitorFromRect((x,y,x+w,y+h),con.MONITOR_DEFAULTTONEAREST)
        work=api.GetMonitorInfo(monitor)["Work"]
        self.area=bounds(rect,work,settings)
        *box,size=placement(rect,work,settings)
        self.box=tuple(box)
        self.drag=None
        self.win=win=tk.Toplevel(overlay.root)
        win.title("调整日志遮罩")
        win.overrideredirect(True)
        win.attributes("-alpha",0,"-topmost",True)
        win.geometry("300x110+0+0")
        win.config(bg=settings.background,highlightbackground="#499cff",highlightcolor="#499cff",highlightthickness=3)
        bar=tk.Frame(win,bg=settings.background)
        bar.pack(fill="x",padx=8,pady=(7,1))
        for title,action in (("保存",True),("取消",False)):
            tk.Button(bar,text=title,command=lambda ok=action:self.finish(ok),font=("Microsoft YaHei UI",-14),
                      cursor="hand2",bg="#0067b8" if action else "#eeeeee",fg="white" if action else "#202020",
                      bd=0,padx=9,pady=2).pack(side="right",padx=2)
        self.caption=tk.Label(bar,bg=settings.background,fg=settings.heading,font=("Microsoft YaHei UI",-14,"bold"))
        self.caption.pack(side="left")
        self.body=tk.Label(win,bg=settings.background,fg=settings.text,anchor="sw",justify="left",
                           text="\n".join(SAMPLES[-settings.rows:]),font=("Microsoft YaHei UI",-size))
        self.body.pack(fill="both",expand=True,padx=10,pady=(0,9))
        win.bind("<ButtonPress-1>",self.start)
        win.bind("<B1-Motion>",self.motion)
        win.bind("<ButtonRelease-1>",lambda _:setattr(self,"drag",None))
        win.bind("<Motion>",self.hover)
        win.bind("<Button-3>",lambda _:self.finish(True))
        win.bind("<Return>",lambda _:self.finish(True))
        win.bind("<Escape>",lambda _:self.finish(False))
        win.protocol("WM_DELETE_WINDOW",lambda:self.finish(False))
        win.update_idletasks()
        self.hwnd=gui.GetParent(win.winfo_id())
        self.place()
        win.attributes("-alpha",max(.65,settings.opacity/100))
        win.grab_set()
        win.focus_set()

    def edge(self,event):
        x,y,w,h=self.box
        a,b=event.x_root-x,event.y_root-y
        return ("n" if b<8 else "s" if b>=h-8 else "")+("w" if a<8 else "e" if a>=w-8 else "")

    def hover(self,event):
        edge=self.edge(event)
        cursor={"n":"size_ns","s":"size_ns","w":"size_we","e":"size_we",
                "sw":"bottom_left_corner","ne":"top_right_corner","nw":"top_left_corner","se":"bottom_right_corner"}
        self.win.config(cursor=cursor.get(edge,"fleur"))

    def start(self,event):
        if not isinstance(event.widget,tk.Button):
            self.drag=(self.box,self.edge(event),event.x_root,event.y_root)

    def motion(self,event):
        if self.drag:
            box,edge,x,y=self.drag
            self.box=drag_box(box,self.area,edge,event.x_root-x,event.y_root-y)
            self.place()

    def place(self):
        x,y,w,h=self.box
        self.caption.config(text=f"拖动调整  ·  {w} × {h}")
        self.body.config(wraplength=w-28)
        gui.SetWindowPos(self.hwnd,con.HWND_TOPMOST,x,y,w,h,con.SWP_SHOWWINDOW)

    def finish(self,ok):
        self.win.grab_release()
        self.win.destroy()
        self.overlay.editor=None
        if ok:
            self.commit(encode_layout(self.box,self.area))


class LogOverlay:
    def __init__(self, root):
        self.root = root
        self.settings=Display()
        self.lines = deque(maxlen=6)
        self.timer = None
        self.ticker = None
        self.started=monotonic()
        self.page=""
        self.resolution=""
        self.editor = None
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-alpha",0.0)
        self.win.geometry("1x1+0+0")
        self.win.configure(bg="#182331")
        self.head = tk.Label(self.win,bg="#182331",fg="#a8c7fa",anchor="w")
        self.head.pack(fill="x",padx=12,pady=(6,2))
        self.metrics=tk.Label(self.win,anchor="w",bd=0)
        self.body = tk.Label(self.win,bg="#182331",fg="#f1f5fb",anchor="nw",justify="left")
        self.body.pack(fill="both",expand=True,padx=12,pady=(0,7))
        self.body.bind("<Configure>",lambda _:self.render_lines())
        self.body_font=None
        self.win.update_idletasks()
        self.hwnd = gui.GetParent(self.win.winfo_id())
        style = gui.GetWindowLong(self.hwnd,con.GWL_EXSTYLE)
        gui.SetWindowLong(self.hwnd,con.GWL_EXSTYLE,style | con.WS_EX_LAYERED |
                          con.WS_EX_TRANSPARENT | con.WS_EX_NOACTIVATE | con.WS_EX_TOOLWINDOW)

    def begin(self, preview,title="咖啡店营业"):
        self.hide()
        self.started=monotonic()
        self.page=""
        self.lines.clear()
        self.body.config(text="")
        self.head.config(text=("识别预览" if preview else title)+"     ·     F8 停止")

    def shop_mode(self,active):
        if active:
            self.normal_settings=self.settings
            self.settings=replace(self.settings,corner="右下",layout=())
        elif hasattr(self,"normal_settings"):
            self.settings=self.normal_settings
            del self.normal_settings
        if hasattr(self,"game_rect"):
            self.show(self.game_rect)

    def show(self, rect):
        self.game_rect=rect
        x,y,w,h = rect
        monitor=api.MonitorFromRect((x,y,x+w,y+h),con.MONITOR_DEFAULTTONEAREST)
        left,top,width,height,size=placement(rect,api.GetMonitorInfo(monitor)["Work"],self.settings)
        font=("Microsoft YaHei UI",-size)
        s=self.settings
        self.win.config(bg=s.background,highlightbackground=s.heading,highlightcolor=s.heading,
                        highlightthickness=1 if s.border else 0)
        self.head.config(font=(*font,"bold"),bg=s.background,fg=s.heading)
        self.resolution=f"{w}×{h}"
        self.stop_tick()
        if s.elapsed or s.resolution or s.stage:
            self.metrics.config(font=("Microsoft YaHei UI",-max(11,size-2)),bg=s.background,fg=s.heading)
            self.metrics.pack(before=self.body,fill="x",padx=12)
            self.tick()
        else:
            self.metrics.pack_forget()
        self.body_font=tkfont.Font(root=self.root,family=font[0],size=-size)
        self.body.config(font=self.body_font,wraplength=0,anchor="sw",bg=s.background,fg=s.text,
                         bd=0,padx=0,pady=0)
        self.render_lines()
        self.win.attributes("-topmost",True,"-alpha",self.settings.opacity/100)
        gui.SetWindowPos(self.hwnd,con.HWND_TOPMOST,left,top,
                         width,height,con.SWP_NOACTIVATE | con.SWP_SHOWWINDOW)

    def stop_tick(self):
        if self.ticker is not None:
            self.root.after_cancel(self.ticker)
            self.ticker=None

    def tick(self):
        self.refresh_metrics()
        self.ticker=self.root.after(1000,self.tick) if self.settings.elapsed else None

    def refresh_metrics(self):
        parts=[]
        if self.settings.elapsed:
            minutes,seconds=divmod(int(monotonic()-self.started),60)
            parts.append(f"{minutes:02d}:{seconds:02d}")
        if self.settings.resolution:
            parts.append(self.resolution)
        if self.settings.stage and self.page:
            parts.append(self.page)
        self.metrics.config(text="  ·  ".join(parts))

    def append(self,msg):
        self.lines.append(msg)
        while len(self.lines)>self.settings.rows:
            self.lines.popleft()
        self.render_lines()

    def render_lines(self):
        if self.body_font is None or not self.lines:
            return
        rows=max(1,self.body.winfo_height()//self.body_font.metrics("linespace"))
        width=max(1,self.body.winfo_width()-4)
        shown=[fit_line(line,width,self.body_font.measure) for line in list(self.lines)[-rows:]]
        self.body.config(text="\n".join(shown))

    def finish(self,outcome="已停止"):
        self.stop_tick()
        self.refresh_metrics()
        self.head.config(text="异环助手   ·   "+outcome)
        if self.settings.linger:
            self.timer=self.root.after(self.settings.linger*1000,self.hide)
        else:
            self.hide()

    def hide(self):
        self.stop_tick()
        if self.timer is not None:
            self.root.after_cancel(self.timer)
        self.timer = None
        self.win.attributes("-topmost",False,"-alpha",0.0)
        gui.SetWindowPos(self.hwnd,con.HWND_NOTOPMOST,0,0,1,1,con.SWP_NOACTIVATE)

