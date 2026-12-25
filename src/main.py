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
from daily_ui import recordings, launch_game
from daily import run_daily
from builtin import run_builtin

ASSETS=Path(__file__).with_name("assets")
BLUE="#0067b8"
INK="#1f1f1f"
MUTED="#536274"
BG="#f6f8fb"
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
    group=panel(parent,fill,10,side=side,padx=4)
    btn=tk.Button(group,text=title,command=fn,bg=fill,fg=fg,activebackground=fill,
                  activeforeground=fg,disabledforeground="#98a6bb",font=(FONT,10,"bold"),
                  cursor="hand2",relief="flat",bd=0,padx=12,pady=4,highlightthickness=0)
    btn.pack()
    return btn


def main():
    root=tk.Tk()
    root.title("异环助手")
    root.iconbitmap(str(ASSETS/"coffee.ico"))
    root.configure(bg=BG)
    left,top_y,right,bottom=api.GetMonitorInfo(api.MonitorFromPoint((0,0)))["Work"]
    sw,sh=right-left,bottom-top_y
    scale=min(root.winfo_fpixels("1i")/96,sw/960,(sh-45)/700,2)
    root.tk.call("tk","scaling",scale*96/72)
    px=lambda n: round(n*scale)
    w,h=min(px(1100),sw-20),min(px(760),sh-55)
    root.minsize(min(w,px(940)),min(h,px(670)))
    root.geometry(f"{w}x{h}+{left+(sw-w)//2}+{top_y+max(0,(sh-h-35)//2)}")
    rail="#ebf0f7"
    sidebar=tk.Frame(root,bg=rail,width=px(210))
    sidebar.pack(side="left",fill="y")
    sidebar.pack_propagate(False)
    brand=tk.Frame(sidebar,bg=rail)
    brand.pack(fill="x",padx=px(20),pady=px(26))
    mark=tk.Canvas(brand,width=px(34),height=px(34),bg=rail,highlightthickness=0)
    mark.pack(side="left",padx=(0,px(10)))
    mark.create_oval(px(2),px(2),px(32),px(32),fill=BLUE,outline="")
    mark.create_polygon(*[px(n) for n in (18,4,15,14,5,18,15,20,18,30,21,20,30,16,21,14)],fill=WHITE)
    label(brand,"异环助手",14,INK,True,side="left")
    label(sidebar,"任务",9,MUTED,anchor="w",padx=px(23),pady=(0,6))
    pages={}
    nav={}
    buttons=[]
    box=tk.Frame(root,bg=BG,padx=px(30),pady=px(21))
    box.pack(fill="both",expand=True)
    top=tk.Frame(box,bg=BG)
    top.pack(fill="x",pady=(0,px(15)))
    page_title=label(top,"每日任务",19,INK,True,side="left")
    status=label(top,"正在查找游戏",9,MUTED,side="right")
    running=label(top,"",9,BLUE,side="right",padx=12)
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
    host=tk.Frame(box,bg=BG)
    host.pack(fill="x")
    def switch(name):
        for key_name,page in pages.items():
            page.pack_forget()
            active=key_name==name
            color="#d8e7fa" if active else rail
            row,strip,icon,caption=nav[key_name]
            row.config(bg=color)
            strip.config(bg=BLUE if active else color)
            for item in (caption,icon):
                item.config(bg=color,fg=BLUE if active else "#334155")
        page_title.config(text=name)
        if name=="运行日志":
            host.pack_forget()
        else:
            if not host.winfo_manager():
                host.pack(fill="x",after=top)
            pages[name].pack(fill="x")
        if name=="自定义录制":
            refresh()

    def navigate(name,symbol):
        row=tk.Frame(sidebar,bg=rail,cursor="hand2")
        row.pack(fill="x",padx=px(10),pady=2)
        strip=tk.Frame(row,width=px(3),bg=rail)
        strip.pack(side="left",fill="y",pady=px(10))
        icon=tk.Label(row,text=chr(symbol),font=("Segoe MDL2 Assets",13),bg=rail)
        icon.pack(side="left",padx=(px(13),px(12)))
        caption=label(row,name,11,side="left",pady=px(10))
        for item in (row,strip,icon,caption):
            item.bind("<Button-1>",lambda e:switch(name))
        row.config(takefocus=True)
        row.bind("<Return>",lambda e:switch(name))
        nav[name]=(row,strip,icon,caption)
        pages[name]=tk.Frame(host,bg=BG)
        return pages[name]

    home=navigate("每日任务",0xe8fd)
    coffee=navigate("咖啡店",0xec32)
    label(sidebar,"工具",9,MUTED,anchor="w",padx=px(23),pady=(px(22),6))
    custom=navigate("自定义录制",0xe7c8)
    navigate("运行日志",0xe9d5)
    label(sidebar,"v1.2.0   ·   预览版",9,MUTED,side="bottom",anchor="w",padx=px(23),pady=px(20))
    launch=tk.Button(sidebar,text="启动游戏",command=lambda:launch_game(root),font=(FONT,10),
                     bg=WHITE,fg=INK,bd=0,relief="flat",cursor="hand2",pady=px(7))
    launch.pack(side="bottom",fill="x",padx=px(18))
    buttons.append(launch)
    hero=panel(home,"#e2efff",18,fill="x")
    art=tk.Canvas(hero,bg=hero["bg"],highlightthickness=0,width=px(190),height=px(125))
    art.pack(side="right",fill="y")
    def draw(event):
        art.delete("all")
        def points(*coords):
            return [px(n) for n in coords]
        art.create_oval(*points(40,8,162,130),fill="#c8e1ff",outline="")
        art.create_oval(*points(61,28,141,108),fill="#f9fcff",outline="#96c4fc",width=px(2))
        art.create_oval(*points(69,36,133,100),outline="#bedbff",width=px(2))
        art.create_polygon(*points(124,40,110,76,79,96,92,60),fill=BLUE)
        art.create_polygon(*points(79,96,92,60,110,76),fill="#81b6f4")
        art.create_oval(*points(97,64,105,72),fill=WHITE,outline="")
        for x,y,r in [(35,45,10),(154,90,8),(147,18,5)]:
            art.create_polygon(*points(x,y-r,x+2,y-2,x+r,y,x+2,y+2,x,y+r,x-2,y+2,x-r,y,x-2,y-2),fill="#549bea")
    art.bind("<Configure>",draw)
    intro=tk.Frame(hero,bg=hero["bg"])
    intro.pack(side="left",padx=px(14),pady=px(6))
    label(intro,"每日一条龙",15,"#123968",True,anchor="w")
    label(intro,"从大世界启动，无需录制。传送后需手动靠近舞台。",10,"#395a7a",anchor="w",pady=(4,px(12)))
    actions=tk.Frame(intro,bg=intro["bg"])
    actions.pack(anchor="w")
    def daily_start(preview):
        begin(preview,(["builtin"],"preview" if preview else "auto"))
    buttons.append(button(actions,"开始执行",lambda:daily_start(False),BLUE,WHITE,"left"))
    buttons.append(button(actions,"识别预览",lambda:daily_start(True),WHITE,BLUE,"left"))
    label(home,"执行流程",11,INK,True,anchor="w",pady=(px(16),px(7)))
    rows=panel(home,WHITE,14,fill="x")
    for i,(name,detail,mode) in enumerate([
        ("每日活跃度","核对 100 活跃度和五档奖励，未领完时暂停","自动检查"),
        ("硬币记 VI","本性像素达到 40 点才前往，出现 F 提示后可重新启动","自动导航"),
        ("战斗与领奖","手动战斗并领取奖励，助手不会补充本性像素","手动操作")]):
        if i:
            tk.Frame(rows,height=1,bg="#edf1f6").pack(fill="x",padx=px(13))
        row=tk.Frame(rows,bg=WHITE)
        row.pack(fill="x",padx=px(14),pady=px(10))
        label(row,f"0{i+1}",10,BLUE,True,side="left",padx=(0,px(16)))
        label(row,name,10,INK,True,side="left")
        label(row,mode,9,BLUE if i<2 else "#985400",side="right")
        label(row,detail,9,MUTED,side="left",padx=px(16))
    custom_card=panel(custom,WHITE,18,fill="x")
    label(custom_card,"录制与回放",13,INK,True,anchor="w",padx=12,pady=6)
    inner=ttk.Frame(custom_card,padding=12)
    inner.pack(fill="x")
    refresh=recordings(inner,lambda *args:begin(*args),buttons)
    card=panel(coffee,WHITE,24,fill="x")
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
    bar=tk.Frame(coffee,bg=BG)
    bar.pack(fill="x",pady=13)
    switch("每日任务")
    logbox=panel(box,WHITE,18,fill="both",expand=True,pady=(px(16),0))
    heading=tk.Frame(logbox,bg=WHITE)
    heading.pack(fill="x",padx=10,pady=5)
    label(heading,"运行日志",11,INK,True,side="left")
    stop=Event()
    halt=button(heading,"停止  F8",stop.set,"#ffeded","#ad3030")
    halt.config(state="disabled")
    label(heading,"按 F8 或切出游戏可停止",9,MUTED,side="right")
    output=tk.Text(logbox,width=56,height=6,bg=WHITE,fg="#334155",wrap="word",bd=0,
                   highlightthickness=0,font=(FONT,10),spacing3=5)
    output.pack(fill="both",expand=True,padx=12,pady=5)
    output.tag_config("time",foreground="#66768b")
    output.insert("end","准备就绪。点击「识别预览」可检查当前游戏画面，不会发送按键或点击。\n","time")
    output.config(state="disabled")
    messages=Queue()
    overlay=LogOverlay(root)
    def begin(preview,daily=None):
        try:
            args=initial if daily else [int(v.get()) for v,_,_ in values]
            if any(not lo<=a<=hi for a,(_,lo,hi) in zip(args,values)):
                raise ValueError
        except ValueError:
            messages.put("请输入整数，局数 1–100，保留 0–700，单局上限 1–99")
            return
        vision,task,size=TASKS[choice.get()]
        if not preview and (not daily or daily[1]=="auto") and needs_admin():
            if not getattr(sys,"frozen",False):
                messagebox.showinfo("需要同等权限","游戏正在以管理员身份运行。请使用安装版，或右键以管理员身份运行 start.bat。")
                return
            resume="请重新选择任务并开始执行。" if daily else "请打开咖啡店并再次点击自动运行。"
            if not messagebox.askokcancel("需要管理员权限","游戏正在以管理员身份运行。是否通过 Windows 确认重启助手？重启后"+resume):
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
        overlay.begin(preview,"每日流程" if daily else "咖啡店营业")
        api.GetAsyncKeyState(key.VK_F8)
        try:
            handle=activate_game()
        except (Stopped,gui.error) as e:
            messages.put(str(e))
            return
        running.config(text="识别预览中" if preview else ("每日任务运行中" if daily else "咖啡店运行中"))
        halt.config(state="normal")
        for btn in buttons:
            btn.config(state="disabled")
        def worker():
            try:
                if daily:
                    groups,mode=daily
                    if groups==["builtin"]:
                        messages.put("内置流程 · 探索指南")
                        run_builtin(preview,stop,messages.put,handle)
                        return
                    messages.put("每日流程 · "+{"auto":"执行","record":"录制","preview":"手动预览"}[mode])
                    run_daily(groups,mode,stop,messages.put,handle)
                    return
                messages.put("正在加载识别模型…" if preview else f"自动运行 · 最多 {args[0]} 局，保留 {args[1]}，单局上限 {args[2]}")
                run(vision,task(*args,messages.put),size,preview,stop,messages.put,handle)
            except Stopped as e:
                messages.put(str(e))
            except Exception as e:
                messages.put(f"执行中止 · {e}")
            finally:
                messages.put(None)
        Thread(target=worker,daemon=False).start()
    buttons.append(button(bar,"自动运行",lambda:begin(False),BLUE,WHITE))
    buttons.append(button(bar,"识别预览 15 秒",lambda:begin(True),"#d3e3fd","#0842a0"))
    def poll():
        try:
            while True:
                msg=messages.get_nowait()
                if msg is None:
                    overlay.finish()
                    running.config(text="")
                    halt.config(state="disabled")
                    refresh()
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



