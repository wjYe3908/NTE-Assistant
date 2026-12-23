import tkinter as tk
from tkinter import ttk
from threading import Event, Thread
from queue import Queue, Empty
from runtime import run, Stopped, activate_game, find_game, gui, api, key
from overlay import LogOverlay
from coffee import CoffeeTask, Vision, SIZE

TASKS = {"店长特供   /   3-10 钢！琴！家！":(Vision,CoffeeTask,SIZE)}


import sys
import subprocess
from pathlib import Path
from datetime import datetime
from tkinter import messagebox
from launch import needs_admin

ASSETS=Path(__file__).with_name("assets")
BLUE="#0b57d0"
INK="#1f1f1f"
MUTED="#536274"
BG="#f0f4f9"
WHITE="#ffffff"
FONT="Microsoft YaHei UI"


def panel(parent,color,radius=18,**options):
    canvas=tk.Canvas(parent,highlightthickness=0,bg=parent["bg"],bd=0)
    canvas.pack(**options)
    inner=tk.Frame(canvas,bg=color)
    def resize(event):
        w,h=event.width,event.height
        r=min(radius,w//2,h//2)
        canvas.delete("surface")
        canvas.create_polygon(0,r,0,0,r,0,w-r,0,w,0,w,r,w,h-r,w,h,w-r,h,
                              r,h,0,h,0,h-r,fill=color,smooth=True,splinesteps=24,tags="surface")
        canvas.tag_lower("surface")
    canvas.bind("<Configure>",resize)
    inner.pack(fill="both",expand=True,padx=radius//2,pady=radius//2)
    return inner


def label(parent,text,size=10,color=INK,bold=False,**options):
    widget=tk.Label(parent,text=text,bg=parent["bg"],fg=color,bd=0,
                    font=(FONT,size,"bold" if bold else "normal"))
    widget.pack(**options)
    return widget


def button(parent,title,fn,fill,fg,side="right"):
    group=panel(parent,fill,26,side=side,padx=4)
    btn=tk.Button(group,text=title,command=fn,bg=fill,fg=fg,activebackground=fill,
                  activeforeground=fg,disabledforeground="#98a6bb",font=(FONT,10,"bold"),
                  cursor="hand2",relief="flat",bd=0,padx=7,pady=0,highlightthickness=0)
    btn.pack()
    return btn


def main():
    root=tk.Tk()
    root.title("异环助手")
    root.iconbitmap(str(ASSETS/"coffee.ico"))
    root.configure(bg=BG)
    scale=min(root.winfo_fpixels("1i")/96,root.winfo_screenheight()/735,1.6)
    root.tk.call("tk","scaling",scale*96/72)
    root.minsize(round(570*scale),round(560*scale))
    box=tk.Frame(root,bg=BG,padx=22,pady=16)
    box.pack(fill="both",expand=True)
    top=tk.Frame(box,bg=BG)
    top.pack(fill="x",pady=(0,14))
    logo=tk.PhotoImage(file=str(ASSETS/"coffee.png")).subsample(2)
    tk.Label(top,image=logo,bg=BG).pack(side="left",padx=(0,12))
    label(top,"异环助手",17,INK,True,side="left")
    badge=panel(top,"#dce8fc",15,side="right")
    status=label(badge,"正在查找游戏",9,"#174ea6",padx=5)
    def detect():
        try:
            hwnd=find_game()
            _,_,w,h=gui.GetClientRect(hwnd)
            state="已最小化" if gui.IsIconic(hwnd) else f"{w} × {h}"
            status.config(text=f"●  已找到异环   {state}")
        except (Stopped,gui.error):
            status.config(text="○  等待游戏窗口")
        root.after(1500,detect)
    detect()
    card=panel(box,WHITE,24,fill="x")
    content=tk.Frame(card,bg=WHITE,padx=11,pady=6)
    content.pack(fill="x")
    label(content,"咖啡店营业",14,INK,True,anchor="w")
    choice=tk.StringVar(value=next(iter(TASKS)))
    if len(TASKS)>1:
        ttk.Combobox(content,textvariable=choice,values=list(TASKS),state="readonly").pack(fill="x")
    else:
        label(content,choice.get(),10,MUTED,anchor="w",pady=(3,12))
    fields=tk.Frame(content,bg=WHITE)
    fields.pack(fill="x")
    values=[]
    initial=[1,0,48]
    if len(sys.argv)==5 and sys.argv[1]=="--settings" and all(v.isdecimal() and len(v)<=3 for v in sys.argv[2:]):
        initial=list(map(int,sys.argv[2:]))
    for i,(title,lo,hi) in enumerate([("最多局数",1,100),("保留活力",0,700),("单局上限",1,99)]):
        area=tk.Frame(fields,bg=WHITE)
        area.pack(side="left",fill="x",expand=True,padx=4)
        label(area,title,10,MUTED,anchor="w",padx=3)
        stepper=panel(area,"#edf3fc",14,fill="x",pady=(5,0))
        v=tk.StringVar(value=str(initial[i]))
        def change(d,val=v,m=lo,n=hi):
            raw=val.get()
            val.set(str(min(n,max(m,(int(raw) if raw.isdecimal() and len(raw)<5 else m)+d))))
        for sign,d,side in [("−",-1,"left"),("+",1,"right")]:
            tk.Button(stepper,text=sign,font=("Segoe UI",13),command=lambda f=change,j=d:f(j),
                      relief="flat",bg=stepper["bg"],fg=BLUE,bd=0,activebackground="#c2e7ff",
                      cursor="hand2",width=2,pady=0).pack(side=side)
        tk.Entry(stepper,textvariable=v,justify="center",bg=stepper["bg"],fg=INK,
                 font=("Segoe UI",13,"bold"),bd=0,width=5).pack(fill="x",expand=True)
        values.append((v,lo,hi))
    label(content,"从柜台或关卡页启动会自动领取并消耗活力。营业中启动只操作锤子。",9,MUTED,anchor="w",pady=(15,2))
    bar=tk.Frame(box,bg=BG)
    bar.pack(fill="x",pady=13)
    logbox=panel(box,WHITE,24,fill="both",expand=True)
    heading=tk.Frame(logbox,bg=WHITE)
    heading.pack(fill="x",padx=10,pady=5)
    label(heading,"运行日志",11,INK,True,side="left")
    label(heading,"按 F8 或切出游戏可停止",9,MUTED,side="right")
    output=tk.Text(logbox,width=56,height=6,bg=WHITE,fg="#334155",wrap="word",bd=0,
                   highlightthickness=0,font=(FONT,10),spacing3=5)
    output.pack(fill="both",expand=True,padx=12,pady=5)
    output.tag_config("time",foreground="#66768b")
    output.insert("end","准备就绪。可先预览 15 秒，检查画面识别。\n","time")
    output.config(state="disabled")
    messages=Queue()
    stop=Event()
    overlay=LogOverlay(root)
    def begin(preview):
        try:
            args=[int(v.get()) for v,_,_ in values]
            if any(not lo<=a<=hi for a,(_,lo,hi) in zip(args,values)):
                raise ValueError
        except ValueError:
            messages.put("请输入整数，局数 1–100，保留 0–700，单局上限 1–99")
            return
        vision,task,size=TASKS[choice.get()]
        if not preview and needs_admin():
            if not getattr(sys,"frozen",False):
                messagebox.showinfo("需要同等权限","游戏正在以管理员身份运行。请使用安装版，或右键以管理员身份运行 start.bat。")
                return
            if not messagebox.askokcancel("需要管理员权限","游戏正在以管理员身份运行。是否通过 Windows 确认重启助手？设置会保留，重启后请再次点击自动运行。"):
                return
            try:
                params=subprocess.list2cmdline(["--settings",*map(str,args)])
                api.ShellExecute(0,"runas",sys.executable,params,str(Path(sys.executable).parent),1)
            except api.error:
                messages.put("未获得管理员权限，未开始任务。仍可使用识别预览。")
                return
            root.destroy()
            return
        stop.clear()
        overlay.begin(preview)
        api.GetAsyncKeyState(key.VK_F8)
        try:
            handle=activate_game()
        except (Stopped,gui.error) as e:
            messages.put(str(e))
            return
        for btn in buttons:
            btn.config(state="disabled")
        def worker():
            try:
                messages.put("正在加载识别模型…" if preview else f"自动运行 · 最多 {args[0]} 局，保留 {args[1]}，单局上限 {args[2]}")
                run(vision,task(*args,messages.put),size,preview,stop,messages.put,handle)
            except Stopped as e:
                messages.put(str(e))
            except Exception as e:
                messages.put(f"执行中止 · {e}")
            finally:
                messages.put(None)
        Thread(target=worker,daemon=False).start()
    buttons=[]
    button(bar,"停止  F8",stop.set,"#fce8e6","#a50e0e","left")
    buttons.append(button(bar,"自动运行",lambda:begin(False),BLUE,WHITE))
    buttons.append(button(bar,"识别预览 15 秒",lambda:begin(True),"#d3e3fd","#0842a0"))
    def poll():
        try:
            while True:
                msg=messages.get_nowait()
                if msg is None:
                    overlay.finish()
                    for btn in buttons:
                        btn.config(state="normal")
                elif isinstance(msg,tuple):
                    overlay.show(msg)
                else:
                    overlay.append(msg)
                    output.config(state="normal")
                    output.insert("end",datetime.now().strftime("%H:%M:%S    "),"time")
                    output.insert("end",msg+"\n")
                    output.see("end")
                    output.config(state="disabled")
        except Empty:
            root.after(100,poll)
    root.protocol("WM_DELETE_WINDOW",lambda:(stop.set(),root.destroy()))
    poll()
    root.mainloop()

if __name__=="__main__":
    if len(sys.argv)==2 and sys.argv[1]=="--check":
        import numpy as np
        Vision().number(np.zeros((720,1280,3),dtype=np.uint8))
        sys.exit(0)
    main()



