"""Floating window controls. Only the local viewer process is managed here."""
import subprocess
import sys
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,colorchooser
from dataclasses import replace
import win32con as con
import win32gui as gui
import win32process
from plans import Display
from overlay import LayoutEditor,SAMPLES
from runtime import find_game,Stopped


def preview_rect(root):
    try:
        hwnd=find_game()
        if not gui.IsIconic(hwnd):
            _,_,w,h=gui.GetClientRect(hwnd)
            if w>=320 and h>=160:
                return (*gui.ClientToScreen(hwnd,(0,0)),w,h)
    except (Stopped,gui.error):
        pass
    return (root.winfo_rootx(),root.winfo_rooty(),root.winfo_width(),root.winfo_height())


class Viewer:
    def __init__(self):
        self.proc=None

    def window(self):
        if not self.proc or self.proc.poll() is not None:
            return None
        matches=[]
        def inspect(hwnd,_):
            if win32process.GetWindowThreadProcessId(hwnd)[1]==self.proc.pid and gui.GetWindowText(hwnd)=="异环助手 · 攻略小窗":
                matches.append(hwnd)
        gui.EnumWindows(inspect,None)
        return matches[0] if matches else None

    def command(self,name):
        hwnd=self.window()
        if hwnd and not gui.IsIconic(hwnd):
            gui.PostMessage(hwnd,0x8041,{"play":1,"rewind":2,"forward":3,"mute":4}[name],0)
            return True
        return False

    def minimize(self):
        hwnd=self.window()
        if hwnd:
            gui.ShowWindow(hwnd,con.SW_SHOWMINNOACTIVE)

    def close(self):
        hwnd=self.window()
        if hwnd:
            gui.PostMessage(hwnd,con.WM_CLOSE,0,0)

    def open(self,parent):
        hwnd=self.window()
        if hwnd:
            gui.ShowWindow(hwnd,con.SW_RESTORE)
            return
        if self.proc and self.proc.poll() is None:
            return
        path=filedialog.askopenfilename(parent=parent,title="选择本地攻略视频",
            filetypes=[("视频文件","*.mp4 *.wmv *.avi *.m4v *.mov")])
        if not path:
            return
        try:
            if getattr(sys,"frozen",False):
                exe=Path(__file__).with_name("GuideViewer.exe")
            else:
                from guide_build import build_viewer
                exe=build_viewer()
            self.proc=subprocess.Popen([str(exe),path])
        except (OSError,subprocess.SubprocessError) as exc:
            messagebox.showerror("攻略小窗",str(exc),parent=parent)


def floating_page(page,prefs,save,overlay,viewer,px,buttons,show_overlay,button,label,panel,preference):
    root=page.winfo_toplevel()
    bg=page["bg"]
    white="#ffffff"
    blue="#0067b8"
    muted="#616161"
    tools=tk.Frame(page,bg=bg)
    tools.pack(fill="x",pady=(0,px(6)))
    label(tools,"攻略视频",11,"#202020",True,side="left")
    buttons.append(button(tools,"打开 / 恢复",lambda:viewer.open(root),blue,white))
    button(tools,"最小化",viewer.minimize,white,blue)
    button(tools,"关闭小窗",viewer.close,white,blue)
    label(page,"本地视频  ·  空格暂停，左右键跳转 5 秒，Esc 关闭。启动游戏任务时自动最小化。",
          9,muted,anchor="w",pady=(0,px(7)))
    preference(page,"游戏内日志","置顶并允许鼠标穿透。位置和外观在下次运行时生效。",show_overlay)
    card=panel(page,white,10,fill="x")
    variables={}
    mapping={"corner":("停靠位置",("左下","右下","左上","右上")),
             "dock":("停靠范围",("屏幕工作区","游戏窗口")),
             "opacity":("不透明度",tuple(str(i)+"%" for i in range(35,101,5))),
             "size":("字号（像素）",("自动","12","14","16","18","20","22")),
             "rows":("日志条数",("2","3","4","5","6")),
             "linger":("结束后保留",("0 秒","2 秒","4 秒","8 秒","15 秒"))}
    def defaults(settings):
        for k,v in variables.items():
            raw=getattr(settings,k)
            if k=="dock":
                raw=mapping[k][1][int(raw)]
            elif k=="opacity":
                raw=f"{raw}%"
            elif k=="size" and not raw:
                raw="自动"
            elif k=="linger":
                raw=f"{raw} 秒"
            v.set(str(raw))
    def preview():
        overlay.settings=prefs.display
        overlay.begin(False,"示例日志")
        overlay.page="魔术舞台交互"
        overlay.head.config(text="异环助手   ·   示例日志   ·   8 秒后隐藏")
        overlay.show(preview_rect(root))
        for msg in SAMPLES:
            overlay.append(msg)
        overlay.timer=root.after(8000,overlay.hide)
    def render():
        for key,widget in swatches.items():
            widget.config(bg=getattr(prefs.display,key))
        border.set(prefs.display.border)
        for key,var in indicators.items():
            var.set(getattr(prefs.display,key))
        defaults(prefs.display)
        corner.config(state="disabled" if prefs.display.layout else "readonly")
        if prefs.display.layout:
            variables["corner"].set("自定义")
        tip.config(text="拖动面板移动，拖动边缘缩放。右键保存，Esc 取消。未找到游戏时以助手窗口预览。")
    def update(settings):
        old=prefs.display
        prefs.display=settings
        if save() is False:
            prefs.display=old
        render()
        if overlay.timer and "示例日志" in overlay.head.cget("text"):
            preview()
    def changed(event=None):
        data={k:v.get() for k,v in variables.items()}
        update(replace(prefs.display,corner=prefs.display.corner if prefs.display.layout else data["corner"],
            dock=data["dock"]=="游戏窗口",opacity=int(data["opacity"][:-1]),
            size=0 if data["size"]=="自动" else int(data["size"]),
            rows=int(data["rows"]),linger=int(data["linger"].split()[0])))
    def edit():
        if overlay.editor is None:
            overlay.hide()
            overlay.editor=LayoutEditor(overlay,preview_rect(root),prefs.display,
                                        lambda layout:update(replace(prefs.display,layout=layout)))
    def color(key):
        value=colorchooser.askcolor(getattr(prefs.display,key),title="选择日志颜色",parent=root)[1]
        if value:
            update(replace(prefs.display,**{key:value}))
    for i,(k,(title,choices)) in enumerate(mapping.items()):
        cell=tk.Frame(card,bg=white)
        cell.grid(row=i//2,column=i%2,sticky="ew",padx=px(15),pady=px(6))
        card.columnconfigure(i%2,weight=1,uniform="pair")
        label(cell,title,10,side="left")
        variables[k]=tk.StringVar()
        field=ttk.Combobox(cell,textvariable=variables[k],values=choices,width=13,state="readonly",font=("Microsoft YaHei UI",10))
        field.pack(side="right")
        field.bind("<<ComboboxSelected>>",changed)
        if k=="corner":
            corner=field
    colors=tk.Frame(card,bg=white)
    colors.grid(row=3,column=0,columnspan=2,sticky="ew",padx=px(15),pady=px(6))
    swatches={}
    for k,title in (("background","背景色"),("heading","标题色"),("text","文字色")):
        label(colors,title,10,side="left")
        sample=tk.Button(colors,width=4,pady=0,relief="solid",bd=1,command=lambda key=k:color(key),cursor="hand2")
        sample.pack(side="left",padx=(px(10),px(30)))
        swatches[k]=sample
    border=tk.BooleanVar()
    tk.Checkbutton(colors,text="显示边框",variable=border,command=lambda:update(replace(prefs.display,border=border.get())),
                   bg=white,activebackground=white,font=("Microsoft YaHei UI",10)).pack(side="right")
    options=tk.Frame(card,bg=white)
    options.grid(row=4,column=0,columnspan=2,sticky="ew",padx=px(15),pady=px(4))
    label(options,"显示指标",10,side="left")
    indicators={}
    for key,title in (("elapsed","运行耗时"),("resolution","窗口分辨率"),("stage","最近识别页面")):
        var=indicators[key]=tk.BooleanVar()
        tk.Checkbutton(options,text=title,variable=var,bg=white,activebackground=white,
                       command=lambda k=key:update(replace(prefs.display,**{k:indicators[k].get()})),
                       font=("Microsoft YaHei UI",10)).pack(side="left",padx=px(14))
    bottom=tk.Frame(page,bg=bg)
    bottom.pack(fill="x",pady=px(7))
    buttons.append(button(bottom,"预览日志",preview,blue,white))
    buttons.append(button(bottom,"隐藏预览",overlay.hide,white,blue))
    buttons.append(button(bottom,"调整位置大小",edit,white,blue,"left"))
    button(bottom,"重置位置",lambda:update(replace(prefs.display,layout=(),corner="左下")),white,blue,"left")
    button(bottom,"恢复默认",lambda:update(Display()),white,blue,"left")
    tip=label(page,"",9,muted,anchor="w")
    render()
