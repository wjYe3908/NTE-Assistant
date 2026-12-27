import tkinter as tk
from tkinter import ttk
from threading import Event, Thread
from time import monotonic
from queue import Queue, Empty
from runtime import run, Stopped, activate_game, find_game, gui, api, key
from overlay import LogOverlay
import run_images
from hotkeys import KeyPage
from floating import Viewer,floating_page
from coffee import CoffeeTask, Vision, SIZE

TASKS = {"店长特供   /   3-10 钢！琴！家！":(Vision,CoffeeTask,SIZE)}


import sys
import subprocess
from pathlib import Path
from datetime import datetime
from tkinter import messagebox, simpledialog, filedialog
from triggers import monitor
from plans import Triggers, Preferences, History, FINISH, STEPS, DEFAULTS, Plan, read_profile, export_profile
from launch import needs_admin
from daily_ui import recordings
from startup import Startup
from appearance import Backdrop
from plans import PAYOUTS
from tray import Tray
from solo import solo_page
from combat_ui import edit_combat
from wait_ui import edit_waits
from notifications import NotificationCenter,notification_page,result_notice,scheduled_notice,Notice
from launch import capture_test
from scheduling import Timetable
from schedule_ui import timer_page,profile_triggers
from tree_ui import sequence_page
from quick_ui import QuickPage
import sqlite3
from daily import run_daily
from cooldowns import Cooldowns
from account_ui import account_editor
from accounts import verify_account
from cooldown_ui import show_routes
from builtin import run_builtin
from settlement import RunReceipt

ASSETS=Path(__file__).with_name("assets")
BLUE="#0067b8"
INK="#202020"
MUTED="#606060"
BG="#f9f9f9"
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
    root.title("异环助手  ·  1.2.32 预览版")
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
    rail="#f2f2f2"
    sidebar=tk.Frame(root,bg=rail,width=px(160))
    sidebar.pack(side="left",fill="y")
    sidebar.pack_propagate(False)
    prefs=Preferences()
    history=History()
    try:
        timetable=Timetable(prefs.path.parent)
    except (sqlite3.Error,OSError) as exc:
        timetable=None
        prefs.warning+=" 定时任务存储不可用 · "+str(exc)
    def save():
        try:
            prefs.save()
        except OSError as e:
            messagebox.showwarning("保存失败",str(e),parent=root)
            return False
    compact=tk.BooleanVar(value=prefs.compact)
    def toggle():
        compact.set(not compact.get())
    def resize_nav():
        sidebar.config(width=px(48 if compact.get() else 160))
        for _,_,_,caption in nav.values():
            if compact.get():
                caption.pack_forget()
            else:
                caption.pack(side="left")
        arrange()
    menu_icon=tk.PhotoImage(width=px(16),height=px(14))
    for y in (1,6,11):
        menu_icon.put(INK,to=(0,px(y),px(16),px(y)+max(1,px(1))))
    menu=tk.Button(sidebar,text="折叠导航",image=menu_icon,
                   relief="flat",bd=0,bg=rail,fg=INK,activebackground="#e4e4e4",
                   padx=px(11),pady=px(9),command=toggle,cursor="hand2")
    menu.pack(anchor="w",padx=px(5),pady=px(5))
    tk.Frame(root,bg="#e5e5e5",width=1).pack(side="left",fill="y")
    pages={}
    nav={}
    groups={}
    parents={"定时运行":"全自动","自定义录制":"全自动","咖啡店":"辅助工具","悬浮小窗":"辅助工具"}
    rail_order=[]
    buttons=[]
    box=tk.Frame(root,bg=BG,padx=px(25),pady=px(18))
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
            start_view.update(hwnd)
            status.config(text=f"●  已找到异环   {state}")
        except (Stopped,gui.error) as exc:
            start_view.update(error=str(exc))
            status.config(text="○  等待游戏窗口")
        root.after(1500,detect)
    host=tk.Frame(box,bg=BG)
    host.pack(fill="x")
    def arrange():
        for name in rail_order:
            row=groups[name][0] if name in groups else nav[name][0]
            row.pack_forget()
        for name in rail_order:
            if name in groups:
                row,arrow=groups[name]
                arrow.config(text=chr(0xe76c if name in prefs.collapsed else 0xe70d))
                if compact.get():
                    continue
            else:
                row,_,icon,_=nav[name]
                child=name in parents and not compact.get()
                if child and parents[name] in prefs.collapsed:
                    continue
                icon.pack_configure(padx=(px(25 if child else 9),px(9)))
            row.pack(side="bottom" if name=="设置" else "top",fill="x",padx=px(4),pady=1)

    def fold(name):
        if name in prefs.collapsed:
            prefs.collapsed.remove(name)
        else:
            prefs.collapsed.append(name)
        arrange()
        save()

    def keyboard(row):
        def move(step):
            rows=[w for w in sidebar.pack_slaves() if isinstance(w,tk.Frame)]
            if row in rows:
                rows[(rows.index(row)+step)%len(rows)].focus_set()
            return "break"
        row.bind("<Up>",lambda _:move(-1))
        row.bind("<Down>",lambda _:move(1))
        row.bind("<FocusIn>",lambda _:row.config(highlightthickness=1,highlightcolor=BLUE))
        row.bind("<FocusOut>",lambda _:row.config(highlightthickness=0))

    def group(name,symbol):
        rail_order.append(name)
        row=tk.Frame(sidebar,bg=rail,cursor="hand2",takefocus=True)
        icon=tk.Label(row,text=chr(symbol),font=("Segoe MDL2 Assets",13),bg=rail,pady=px(7))
        icon.pack(side="left",padx=(px(12),px(9)))
        arrow=tk.Label(row,font=("Segoe MDL2 Assets",8),bg=rail)
        arrow.pack(side="right",padx=px(9))
        caption=label(row,name,10,side="left")
        groups[name]=(row,arrow)
        def hover(color):
            for w in (row,icon,arrow,caption):
                w.configure(bg=color)
        row.bind("<Enter>",lambda _:hover("#eaeaea"))
        row.bind("<Leave>",lambda _:hover(rail))
        for w in (row,icon,arrow,caption):
            w.bind("<Button-1>",lambda _:fold(name))
        row.bind("<Return>",lambda _:fold(name))
        keyboard(row)

    def switch(name):
        if not compact.get() and parents.get(name) in prefs.collapsed:
            fold(parents[name])
        for key_name,page in pages.items():
            page.pack_forget()
            active=key_name==name
            color="#e5e5e5" if active else rail
            row,strip,icon,caption=nav[key_name]
            row.config(bg=color)
            strip.config(bg=BLUE if active else color)
            for item in (caption,icon):
                item.config(bg=color,fg=INK)
        page_title.config(text=name)
        if name=="运行日志":
            host.pack_forget()
        else:
            if not host.winfo_manager():
                host.pack(fill="x",after=top)
            pages[name].pack(fill="x")
        if name=="快速运行":
            quick_page.open()
        if name=="任务计划":
            refresh_order()
        if name=="定时运行":
            refresh_timers()
        if name=="自定义录制":
            refresh()

    def navigate(name,symbol,side="top"):
        rail_order.append(name)
        row=tk.Frame(sidebar,bg=rail,cursor="hand2")
        row.pack(side=side,fill="x",padx=px(4),pady=1)
        strip=tk.Frame(row,width=px(3),bg=rail)
        strip.pack(side="left",fill="y",pady=px(10))
        icon=tk.Label(row,text=chr(symbol),font=("Segoe MDL2 Assets",13),bg=rail)
        icon.pack(side="left",padx=(px(9),px(12)))
        caption=label(row,name,10,side="left")
        icon.config(pady=px(7))
        def hover(entered):
            if page_title.cget("text")==name:
                return
            for item in (row,strip,icon,caption):
                item.configure(bg="#eaeaea" if entered else rail)
        row.bind("<Enter>",lambda e:hover(True))
        row.bind("<Leave>",lambda e:hover(False))
        for item in (row,strip,icon,caption):
            item.bind("<Button-1>",lambda e:switch(name))
        row.config(takefocus=True)
        row.bind("<Return>",lambda e:switch(name))
        keyboard(row)
        nav[name]=(row,strip,icon,caption)
        pages[name]=tk.Frame(host,bg=BG)
        return pages[name]

    startup=navigate("启动",0xe768)
    home=navigate("每日任务",0xe8fd)
    trigger_page=navigate("实时触发",0xe916)
    quick=navigate("快速运行",0xe945)
    independent=navigate("独立任务",0xe7fc)
    order_page=navigate("任务计划",0xe8a5)
    group("全自动",0xe99a)
    timed_page=navigate("定时运行",0xe823)
    custom=navigate("自定义录制",0xe7c8)
    group("辅助工具",0xe90f)
    coffee=navigate("咖啡店",0xec32)
    floating=navigate("悬浮小窗",0xe8b2)
    hotkeys=navigate("快捷键",0xe765)
    notify_page=navigate("通知设置",0xea8f)
    navigate("运行日志",0xe9d5)
    settings=navigate("设置",0xe713,"bottom")
    start_view=Startup(startup,prefs,px,save,buttons,button,panel,label,{
        "capture":lambda:begin(True,capture=True,label_text="测试捕获"),
        "watch":lambda:start_trigger(True),"preview":lambda:daily_start(True)})
    detect()
    quick_page=QuickPage(quick,prefs,px,save,lambda *a,**kw:begin(*a,**kw),
                         lambda:str(selector.cget("state"))=="disabled",lambda:stop.set(),lambda:view_history())
    show_overlay=tk.BooleanVar(value=prefs.overlay)
    tray_enabled=tk.BooleanVar(value=prefs.tray)
    def preference(parent,name,detail,variable):
        block=panel(parent,WHITE,10,fill="x",pady=4)
        line=tk.Frame(block,bg=WHITE)
        line.pack(fill="x",padx=px(10),pady=px(6))
        control=tk.Canvas(line,bg=WHITE,width=px(44),height=px(24),highlightthickness=0,
                          cursor="hand2",takefocus=True)
        control.pack(side="right")
        def paint(*args):
            control.delete("all")
            enabled=variable.get()
            color=BLUE if enabled else "#767676"
            control.create_line(px(12),px(12),px(32),px(12),fill=color,width=px(20),capstyle="round")
            x=32 if enabled else 12
            control.create_oval(px(x-6),px(6),px(x+6),px(18),fill=WHITE,outline="")
        variable.trace_add("write",paint)
        paint()
        for event in ("<Button-1>","<space>"):
            control.bind(event,lambda e:variable.set(not variable.get()))
        label(line,name,10,INK,anchor="w")
        label(line,detail,9,MUTED,anchor="w",pady=(3,0))

    label(settings,"通用",11,INK,True,anchor="w",pady=8)
    preference(settings,"游戏内日志","默认在屏幕左下角显示，可在「悬浮小窗」调整位置和外观。",show_overlay)
    preference(settings,"收起导航栏","只显示图标，也可以点击左上角菜单切换。",compact)
    preference(settings,"关闭时最小化到系统托盘","关闭窗口后继续执行定时任务。单击托盘图标恢复，右键可退出。",tray_enabled)
    backdrop=Backdrop(root,prefs,save)
    backdrop.controls(settings,px,button,label,panel)
    appearance=panel(settings,WHITE,10,fill="x",pady=4)
    button(appearance,"调整遮罩",lambda:switch("悬浮小窗"),WHITE,BLUE)
    label(appearance,"遮罩显示与样式",10,anchor="w",padx=px(10))
    label(appearance,"拖动位置、调整大小或更改日志配色。",9,MUTED,anchor="w",padx=px(10),pady=(px(3),0))
    def update_preferences(*_):
        prefs.overlay=show_overlay.get()
        prefs.tray=tray_enabled.get()
        prefs.compact=compact.get()
        resize_nav()
        save()
    tray_enabled.trace_add("write",update_preferences)
    compact.trace_add("write",update_preferences)
    show_overlay.trace_add("write",update_preferences)
    resize_nav()
    label(settings,"设置自动保存   ·   F8 停止任务   ·   异环助手 1.2.32 预览版",9,MUTED,anchor="w",pady=12)
    config=tk.StringVar(value=prefs.current)
    tools=tk.Frame(home,bg=BG)
    tools.pack(fill="x",pady=(0,px(18)))
    label(tools,"配置",10,INK,side="left",padx=(0,px(10)))
    selector=ttk.Combobox(tools,textvariable=config,values=list(prefs.plans),
                          state="readonly",width=15,font=(FONT,10))
    selector.pack(side="left",ipady=px(4))
    revisions=[]
    def update_plan(**changes):
        old=prefs.plan
        prefs.change(**changes)
        if old!=prefs.plan:
            revisions.append(({**prefs.plans,prefs.current:old},prefs.wait_library))
            del revisions[:-30]
            stages.clear()
    def undo_plan():
        if not revisions or str(selector.cget("state"))=="disabled":
            return
        prefs.plans,prefs.wait_library=revisions.pop()
        for i,k in enumerate(STEPS):
            flags[i].set(getattr(prefs.plan,k))
        stages.clear()
        save()
        select_task(selected[0])

    trigger_top=tk.Frame(trigger_page,bg=BG)
    trigger_top.pack(fill="x",pady=(0,px(7)))
    live_state=label(trigger_top,"未启动",11,INK,True,side="left")
    trigger_vars={}
    delay=tk.StringVar(value=str(prefs.triggers.interval))
    def change_trigger(*_):
        prefs.triggers=Triggers(**{k:v.get() for k,v in trigger_vars.items()},interval=int(delay.get()))
        save()
        if str(selector.cget("state"))!="disabled":
            live_state.config(text="设置下次生效")
        else:
            live_state.config(text="允许指定交互" if prefs.triggers.interactive else "只提示")
    def start_trigger(preview):
        rules=prefs.triggers
        if not preview and rules.interactive:
            allowed="、".join(name for key_name,name in (("stage","魔术舞台"),("gift","领取纪念品")) if getattr(rules,key_name))
            if not messagebox.askokcancel("启动实时触发",f"以下提示连续出现三帧时将按 F 一次：{allowed}。\n请保持游戏在前台，按 F8 停止。",parent=root):
                return
        begin(preview or not rules.interactive,label_text="实时触发",watch=rules)
    buttons.append(button(trigger_top,"启动监听",lambda:start_trigger(False),BLUE,WHITE))
    buttons.append(button(trigger_top,"只读预览",lambda:start_trigger(True),WHITE,INK))
    interval=ttk.Combobox(trigger_top,state="readonly",width=5,values=("250","400","800"),textvariable=delay)
    interval.pack(side="left",padx=(px(22),px(5)))
    label(trigger_top,"毫秒 / 次",9,MUTED,side="left")
    for k,title,desc in [
        ("stage","自动交互 · 魔术舞台","识别大世界界面与舞台提示后按 F。仅打开副本列表。"),
        ("gift","自动交互 · 领取纪念品","识别副本内魔术帽的交互提示后按 F。普通或双倍领取需手动确认。"),
        ("activity","活跃度提醒","查看探索指南时提示领取进度、满分候选和已领状态。"),
        ("balance","本性像素提醒","按当前配置预留量估算普通领取次数，提示余额不足或领取费用。"),
        ("battle","挑战状态提醒","提示副本起点、挑战结果和魔术帽方向。")]:
        v=tk.BooleanVar(value=getattr(prefs.triggers,k))
        trigger_vars[k]=v
        preference(trigger_page,title,desc,v)
        v.trace_add("write",change_trigger)
    delay.trace_add("write",change_trigger)
    live_state.config(text="允许指定交互" if prefs.triggers.interactive else "只提示")
    label(trigger_page,"独立运行，设置下次启动生效。切出游戏或按 F8 停止。监听期间定时任务会跳过。",
          9,MUTED,anchor="w",pady=px(6))

    def edit_profile(command):
        name=None
        if command=="删除":
            if not messagebox.askyesno("删除配置",f"删除「{prefs.current}」？",parent=root):
                return
        else:
            name=simpledialog.askstring(command+"配置","配置名称",parent=root,
                                       initialvalue=prefs.current if command=="重命名" else "")
            if name is None:
                return
        try:
            old=prefs.current
            if timetable and command=="删除" and any(t.kind=="profile" and t.profile==old for _,t,_,_ in timetable.entries()):
                raise ValueError("请先修改或删除引用此配置的定时任务。")
            prefs.edit(command,name)
            if timetable and command=="重命名":
                timetable.rename(old,prefs.current)
            refresh_order()
        except ValueError as e:
            messagebox.showinfo("配置",str(e),parent=root)
            return
        selector.configure(values=list(prefs.plans))
        config.set(prefs.current)

    def transfer_profile(importing):
        try:
            if not importing:
                path=filedialog.asksaveasfilename(parent=root,defaultextension=".json",
                    filetypes=[("配置文件","*.json")],initialfile="NTE-profile.json")
                if path:
                    export_profile(Path(path),prefs.current,prefs.plan)
                    messages.put("已导出配置 · "+prefs.current)
                return
            path=filedialog.askopenfilename(parent=root,filetypes=[("配置文件","*.json")])
            if not path:
                return
            name,profile=read_profile(Path(path))
            if profile.payout!=PAYOUTS[0] or profile.defer_activity or profile.activity_last or profile.mission_points or profile.income:
                from dataclasses import replace
                profile=replace(profile,payout=PAYOUTS[0],rounds=1,leave=False,defer_activity=False,activity_last=False,mission_points=False,income=False)
                messages.put("导入时已关闭一咖舍收益、任务积分领取、副本后复查并恢复手动确认费用，需要自动领取请在配置中重新开启。")
            enabled="、".join(tasks[i][0] for i,key_name in enumerate(STEPS) if getattr(profile,key_name)) or "全部关闭"
            if profile.claim_activity:
                enabled+="（含实验性活跃奖励领取）"
            for key_name,title in arena_options:
                if getattr(profile,key_name):
                    enabled+="\n实验 · "+title
            if profile.combat:
                enabled+="\n战斗策略 · "+profile.combat_summary
            if profile.wait_summary:
                enabled+="\n高级设置 · "+profile.wait_summary
            suggested=name
            index=2
            while suggested in prefs.plans:
                suggested=f"{name[:18]} ({index})"
                index+=1
            newname=simpledialog.askstring("导入配置",f"启用任务  {enabled}\n预留像素  {profile.reserve}   ·   等待 {profile.timeout} 秒\n\n保存为新配置",parent=root,initialvalue=suggested)
            if newname is None:
                return
            prefs.edit("新建",newname)
            prefs.plans[prefs.current]=profile
            selector.configure(values=list(prefs.plans))
            config.set(prefs.current)
            messages.put("配置已导入，未执行 · "+prefs.current)
        except (OSError,ValueError,TypeError,RecursionError) as exc:
            messagebox.showerror("配置文件",str(exc),parent=root)

    arena_options=(("approach","沿红毯靠近舞台"),("combat","进入硬币记 VI 后尝试战斗"),
                   ("souvenir","靠近正前方魔术帽，按 F 打开领取页"))

    def plan_settings():
        dlg=tk.Toplevel(root)
        dlg.title("配置设置")
        dlg.transient(root)
        dlg.grab_set()
        dlg.configure(bg=BG,padx=px(20),pady=px(18))
        label(dlg,prefs.current,13,INK,True,anchor="w")
        fields={}
        for key_name,desc,limit in [("reserve","保留本性像素（0–320）",320),("timeout","页面等待秒数（5–90）",90)]:
            line=tk.Frame(dlg,bg=BG)
            line.pack(fill="x",pady=10)
            label(line,desc,10,side="left",padx=(0,20))
            var=tk.StringVar(value=str(getattr(prefs.plan,key_name)))
            fields[key_name]=var
            ttk.Spinbox(line,from_=0 if key_name=="reserve" else 5,to=limit,
                        width=7,textvariable=var).pack(side="right")
        label(dlg,"进入前核对费用和预留量，余额不足不补充。",9,MUTED,pady=8)
        auto_claim=tk.BooleanVar(value=prefs.plan.claim_activity)
        ttk.Checkbutton(dlg,text="实验 · 满 100 分时尝试领取活跃奖励",variable=auto_claim).pack(anchor="w",pady=8)
        label(dlg,"仅尝试一次。未实机验证，请先使用识别预览。",9,MUTED,pady=4)
        label(dlg,"硬币记  ·  实验功能",10,INK,True,anchor="w",pady=6)
        switches={}
        for k,title in arena_options:
            switches[k]=tk.BooleanVar(value=getattr(prefs.plan,k))
            ttk.Checkbutton(dlg,text=title,variable=switches[k]).pack(anchor="w",pady=3)
        line=tk.Frame(dlg,bg=BG)
        line.pack(fill="x",pady=px(5))
        label(line,"本性像素领取策略",10,side="left")
        payout=tk.StringVar(value=prefs.plan.payout)
        ttk.Combobox(line,textvariable=payout,values=PAYOUTS,width=14,state="readonly").pack(side="right")
        limit=tk.StringVar(value=str(prefs.plan.rounds))
        leave=tk.BooleanVar(value=prefs.plan.leave)
        line=tk.Frame(dlg,bg=BG)
        line.pack(fill="x",pady=px(4))
        label(line,"最多挑战局数",10,side="left")
        ttk.Spinbox(line,textvariable=limit,from_=1,to=9,width=4).pack(side="left",padx=px(8))
        tk.Checkbutton(line,text="结算后尝试退出",variable=leave,bg=BG,activebackground=BG,
                       font=(FONT,10)).pack(side="right")
        demo=tk.StringVar(value="360")
        calc=tk.Frame(dlg,bg=BG)
        calc.pack(fill="x",pady=px(4))
        label(calc,"试算余额",10,side="left")
        ttk.Spinbox(calc,textvariable=demo,from_=0,to=360,width=5).pack(side="left",padx=px(8))
        label(calc,"仅供预览，进场时重新识别",9,MUTED,side="right")
        estimate=label(dlg,"",9,BLUE,anchor="w",pady=5)
        def explain(*_):
            active=payout.get()!=PAYOUTS[0]
            for control in line.winfo_children()[1:]:
                control.config(state="normal" if active else "disabled")
            try:
                if active:
                    sample=Plan(souvenir=True,payout=payout.get(),rounds=int(limit.get()),reserve=int(fields["reserve"].get()))
                    amount=int(demo.get())
                    if not 0<=amount<=360:
                        raise ValueError
                    costs=sample.prices(amount)
                    text=f"{len(costs)} 局 · 预计消耗 {sum(costs)} 点 · 剩余 {amount-sum(costs)} 点"
                else:
                    text="手动确认时不自动连战或退出。"
            except ValueError:
                text="请检查局数、试算余额与保留量。"
            estimate.config(text=text)
        for variable in (payout,limit,fields["reserve"],demo):
            variable.trace_add("write",explain)
        explain()
        def apply_settings():
            try:
                options={k:int(v.get()) for k,v in fields.items()}
                if payout.get()!=PAYOUTS[0]:
                    if not (prefs.plan.enter and prefs.plan.rewards and switches["souvenir"].get()):
                        messagebox.showwarning("配置设置","自动领取需要启用进入副本、战斗与领奖和靠近魔术帽。",parent=dlg)
                        return
                    rounds=int(limit.get())
                    if not 1<=rounds<=9:
                        raise ValueError
                    changed=(payout.get(),rounds,leave.get())!=(prefs.plan.payout,prefs.plan.rounds,prefs.plan.leave) or options["reserve"]<prefs.plan.reserve
                    if changed and not messagebox.askokcancel("启用实验性自动领取",
                            f"每次执行「{prefs.current}」按{payout.get()}领取，最多 {rounds} 局。\n"
                            "这会消耗本性像素，也适用于引用该配置的任务计划和定时任务。\n"
                            "请确认领取方式和消耗上限。确认启用？",parent=dlg,default="cancel"):
                        return
                options.update(rounds=int(limit.get()) if payout.get()!=PAYOUTS[0] else 1,
                               leave=leave.get() if payout.get()!=PAYOUTS[0] else False)
                update_plan(claim_activity=auto_claim.get(),payout=payout.get(),**{k:v.get() for k,v in switches.items()},**options)
            except ValueError:
                messagebox.showwarning("配置设置","请输入范围内的整数。",parent=dlg)
                return
            save()
            select_task(selected[0])
            dlg.destroy()
        button(dlg,"保存",apply_settings,BLUE,WHITE)
        button(dlg,"取消",dlg.destroy,WHITE,INK)

    def commit_settings(changes):
        old=prefs.plan
        prefs.change(**changes)
        if save() is False:
            prefs.plans[prefs.current]=old
            return False
        if old!=prefs.plan:
            revisions.append(({**prefs.plans,prefs.current:old},prefs.wait_library))
            del revisions[:-30]
            stages.clear()
        select_task(selected[0])

    def combat_settings():
        if str(selector.cget("state"))!="disabled":
            edit_combat(root,prefs,px,commit_settings)

    def commit_waits(changes,library):
        before=(prefs.plans,prefs.wait_library)
        prefs.set_waits(library,changes)
        if save() is False:
            prefs.plans,prefs.wait_library=before
            return False
        if before!=(prefs.plans,prefs.wait_library):
            revisions.append(before)
            del revisions[:-30]
            stages.clear()
        select_task(selected[0])

    def manage_accounts():
        def commit(accounts,key):
            old=prefs.accounts,prefs.plan
            prefs.accounts=accounts
            prefs.change(account=key)
            if save() is False:
                prefs.accounts,prefs.plans[prefs.current]=old
                return False
            revisions.clear()
            select_task(selected[0])
            messages.put("运行账号 · "+prefs.accounts.get(key,"不绑定账号"))
        if str(selector.cget("state"))!="disabled":
            account_editor(root,prefs,px,commit)

    def advanced_settings():
        if str(selector.cget("state"))!="disabled":
            edit_waits(root,prefs,px,selected[0],commit_waits)

    def daily_start(preview,first=None):
        plan=prefs.plan if first is None else prefs.plan.starting_at(STEPS[first])
        if not plan.enabled() or (first is not None and not getattr(plan,STEPS[first])):
            messagebox.showinfo("每日任务","请先启用要运行的任务。",parent=root)
            return
        begin(preview,(["builtin"],"preview" if preview else "auto"),plan,dashboard=True,profile=prefs.current)

    def popup(widget,choices):
        context=tk.Menu(widget,tearoff=False,font=(FONT,10))
        for title_text,callback in choices:
            context.add_command(label=title_text,command=callback)
        try:
            context.tk_popup(widget.winfo_rootx(),widget.winfo_rooty()+widget.winfo_height())
        finally:
            context.grab_release()
            context.destroy()

    def profile_hint(widget,title):
        tip=tk.Label(root,text=title+"配置",font=(FONT,9),fg=INK,bg=WHITE,
                     highlightthickness=1,highlightbackground="#dddddd",padx=px(8),pady=px(4))
        def show(event):
            tip.place(x=widget.winfo_rootx()-root.winfo_rootx(),
                      y=widget.winfo_rooty()-root.winfo_rooty()+widget.winfo_height())
            tip.lift()
        widget.bind("<Enter>",show)
        for event in ("<Leave>","<Button-1>","<Unmap>"):
            widget.bind(event,lambda _:tip.place_forget(),add="+")
    for title,glyph in (("新建",0xe710),("重命名",0xe70f),("删除",0xe74d)):
        action=tk.Button(tools,text=chr(glyph),command=lambda cmd=title:edit_profile(cmd),
                         bg=BG,activebackground="#e6eef7",relief="flat",bd=0,padx=px(7),pady=px(6),
                         font=("Segoe MDL2 Assets",11),cursor="hand2",fg=INK)
        action.pack(side="left")
        profile_hint(action,title)
        buttons.append(action)
    more=button(tools,"管理 ▾",lambda:popup(more,[
        (name+"配置",lambda cmd=name:edit_profile(cmd)) for name in ("新建","复制","重命名","删除")
    ]+[("配置设置…",plan_settings),("战斗策略…",combat_settings),("高级设置…",advanced_settings),("管理账号…",manage_accounts),("查看路线 CD…",lambda:show_routes(root,prefs,px,"配置 · "+prefs.current)),("导入配置…",lambda:transfer_profile(True)),("导出配置…",lambda:transfer_profile(False))]),WHITE,INK,"left")
    buttons.append(more)
    triggers=button(tools,"定时与热键",lambda:profile_triggers(root,prefs,timetable,modify_timer,keys_page,px),WHITE,INK,"left")
    buttons.append(triggers)
    start_daily=button(tools,"开始执行",lambda:daily_start(False),BLUE,WHITE)
    def set_running(active):
        start_daily.config(text="停止运行" if active else "开始执行",
                           command=stop.set if active else lambda:daily_start(False),
                           bg="#b42318" if active else BLUE,activebackground="#b42318" if active else BLUE)
        start_daily.master.config(bg=start_daily["bg"])
    preview_daily=button(tools,"识别预览",lambda:daily_start(True),WHITE,INK)
    buttons.append(preview_daily)
    for control in (more,triggers,start_daily,preview_daily):
        control.configure(padx=5)
    last_run=tk.Button(tools,command=lambda:view_history(prefs.current),bd=0,relief="flat",bg=BG,fg=BLUE,
                       font=(FONT,9),cursor="hand2",activebackground="#e8f2fa")
    last_run.pack(side="right",padx=px(2))
    def recent():
        row=next(iter(history.search(profile=prefs.current)),None)
        last_run.config(text=(row["time"][11:16]+" · "+row.get("status","旧记录")[:4]) if row else "配置记录")
    recent()
    body=tk.Frame(home,bg=BG)
    body.pack(fill="x")
    tasklist=tk.Frame(body,bg=BG,width=px(270),height=px(318))
    tasklist.pack(side="left",fill="y",padx=(0,px(18)))
    tasklist.pack_propagate(False)
    body.bind("<Configure>",lambda e:tasklist.config(width=max(px(264),min(px(320),round(e.width/3.2)))))
    list_head=tk.Frame(tasklist,bg=BG)
    list_head.pack(fill="x",pady=(0,px(7)))
    label(list_head,"任务清单",11,INK,True,side="left")
    undo_daily=tk.Button(list_head,text="撤销",command=undo_plan,relief="flat",bg=BG,bd=0,
                         font=(FONT,9),fg=BLUE,disabledforeground="#999999",cursor="hand2")
    undo_daily.pack(side="right",padx=px(6))
    count_label=label(list_head,"",9,MUTED,side="right")
    details=tk.Frame(body,bg=BG)
    details.pack(side="left",fill="both",expand=True)
    tasks=[
        ("每日活跃度",0xe9d5,"自动检查","从大世界按 F1 打开探索指南。","活跃度目标","100 / 100","继续条件","五档奖励均已领取","如有未完成的任务或奖励，请手动处理后重新运行。"),
        ("硬币记导航",0xe707,"自动导航","核对材料分类和副本名称后传送。","传送目标","胡迪尼的魔术舞台","最低本性像素","40 点","传送后请手动靠近红幕，出现 F 交互提示时重新启动。"),
        ("进入副本",0xe7fc,"条件执行","核对关卡标题、难度和消耗。","目标副本","硬币记 VI","像素不足时","停止，不补充","进入副本后请手动完成战斗，靠近魔术帽并按 F。"),
        ("战斗与领奖",0xe7c1,"手动操作","助手可识别挑战结果和领取费用。","普通领取","40 点","双倍领取","80 点","请手动选择领取方式并退出。助手不会自动确认消耗。")
    ]
    tiles=[]
    selected=[0]
    flags=[tk.BooleanVar(value=getattr(prefs.plan,k)) for k in STEPS]
    def set_step(index):
        update_plan(**{STEPS[index]:flags[index].get()})
        save()
        select_task(index)

    dots=[]
    subtitles=[]
    stages={}
    def tile_order():
        return [STEPS.index(k) for k in prefs.plan.order]+[4]

    def move_focus(index,delta):
        order=tile_order()
        tiles[order[max(0,min(4,order.index(index)+delta))]][0].focus_set()

    def paint():
        order=tile_order()
        if getattr(paint,"order",None)!=order:
            for row,_ in tiles:
                row.pack_forget()
            for n in order:
                tiles[n][0].pack(fill="x",pady=(0,px(4)))
            paint.order=order
        undo_daily.config(state="normal" if revisions else "disabled")
        count_label.config(text=f"已启用 {sum(f.get() for f in flags)} / 4")
        captions=["满分尝试领取" if prefs.plan.claim_activity else "检查五档活跃奖励",
                  f"硬币记 VI  ·  至少 {prefs.plan.threshold} 点",
                  "尝试靠近舞台" if prefs.plan.approach else "等待舞台交互",
                  "辅助战斗" if prefs.plan.combat and prefs.plan.enter else "手动战斗",
                  prefs.plan.finish]
        if prefs.plan.souvenir:
            captions[3]+=" · 靠近魔术帽"
        if prefs.plan.auto_payout:
            captions[3]=("辅助战斗" if prefs.plan.combat else "手动战斗")+" · "+prefs.plan.payout
        if prefs.plan.coin_first:
            captions[0]="退出后领取活跃奖励" if prefs.plan.claim_activity else "退出后检查活跃度"
            if prefs.plan.rounds==9 and prefs.plan.payout=="普通 40":
                captions[3]=f"每局 40 点 · 不足 {prefs.plan.threshold} 点退出"
        for n,(row,items) in enumerate(tiles):
            active=n==selected[0]
            on=n==4 or flags[n].get()
            bg="#e7f1fb" if active else WHITE
            if n<4:
                day_checks[n].configure(style="ActiveDay.TCheckbutton" if active else "Day.TCheckbutton")
            items[2].config(fg=INK if on else "#868686")
            row.config(highlightbackground="#c5ddf3" if active else "#e6e6e6")
            for item in items:
                item.config(bg=bg)
            text,color=stages.get(n,(captions[n],"#a5a5a5"))
            dots[n].configure(fg=color)
            subtitles[n].config(text=text if on else "已关闭",fg=MUTED if on else "#888888")
            items[-1].config(bg=BLUE if active else bg)

    def inline_option(parent,key,title,index):
        line=tk.Frame(parent,bg=WHITE)
        tk.Frame(parent,bg="#ededed",height=1).pack(fill="x")
        line.pack(fill="x",padx=px(12),pady=px(6))
        label(line,title,10,INK,side="left")
        label(line,"实验",9,"#986000",side="left",padx=px(7))
        enabled=getattr(prefs.plan,key)
        control=tk.Canvas(line,bg=WHITE,width=px(44),height=px(24),highlightthickness=0,
                          cursor="hand2",takefocus=True)
        control.pack(side="right")
        control.create_line(px(12),px(12),px(32),px(12),fill=BLUE if enabled else "#808080",
                            width=px(20),capstyle="round")
        x=32 if enabled else 12
        control.create_oval(px(x-6),px(6),px(x+6),px(18),fill=WHITE,outline="")
        def toggle_option(event):
            if str(selector.cget("state"))!="disabled":
                if key=="defer_activity" and not enabled and not messagebox.askokcancel(
                        "活跃未满时继续挑战",
                        "开启后，识别到活跃度未满也将按配置挑战硬币记并消耗本性像素。退出后只复查一次，不追加局数。此选项也适用于使用该配置的定时任务。",
                        parent=root):
                    return
                update_plan(**{key:not enabled})
                save()
                select_task(index)
        control.bind("<Button-1>",toggle_option)
        control.bind("<space>",toggle_option)

    def select_task(index):
        selected[0]=index
        paint()
        for child in details.winfo_children():
            child.destroy()
        if index==4:
            label(details,"完成后",12,INK,True,anchor="w",pady=(0,px(9)))
            card=panel(details,WHITE,10,fill="x")
            label(card,"每日任务结束时",11,INK,True,anchor="w",padx=px(12),pady=px(8))
            choice_after=tk.StringVar(value=prefs.plan.finish)
            def changed():
                if str(selector.cget("state"))=="disabled":
                    choice_after.set(prefs.plan.finish)
                    return
                update_plan(finish=choice_after.get())
                save()
                paint()
            for option in FINISH:
                tk.Frame(card,bg="#ededed",height=1).pack(fill="x")
                tk.Radiobutton(card,text=option,value=option,variable=choice_after,command=changed,
                               bg=WHITE,activebackground=WHITE,font=(FONT,10),anchor="w",
                               padx=px(10),pady=px(9)).pack(fill="x")
            label(details,"仅对本页手动启动的执行生效。预览和定时运行不会打开新窗口。",
                  9,MUTED,anchor="w",pady=px(9)).config(wraplength=px(370),justify="left")
            return
        name,_,mode,brief,a,b,c,d,note=tasks[index]
        if index==0 and prefs.plan.claim_activity:
            mode="实验 · 尝试领取"
            note="满分并识别到候选奖励时点击一次。只有核对五档对勾后才继续。"
        if index==0 and prefs.plan.defer_activity:
            if prefs.plan.can_defer:
                c,d="未满时","按预算挑战并复查"
                note="退出后复查一次，不追加局数。"+("满分时尝试领取一次。" if prefs.plan.claim_activity else "奖励需手动领取。")
            else:
                note="复查未生效。需启用四项任务、靠近魔术帽、自动领取和尝试退出。"
        if index==0 and prefs.plan.mission_points:
            brief="未满时先核对「领取」按钮，点击后复核分数。"
        if index==0 and prefs.plan.income:
            brief="从大世界按 F5 提取收益，返回后再检查活跃度。"
        if index==0 and prefs.plan.coin_first:
            mode="副本后执行"
            brief="退出副本或像素不足时，打开探索指南核对活跃度。"
            c,d="目标","100 / 100"
            note="先领任务积分，满分后尝试领奖并核对五档对勾。" if prefs.plan.mission_points and prefs.plan.claim_activity else "按下方设置检查任务积分与活跃度奖励。"
        if index==1 and prefs.plan.approach and prefs.plan.enter:
            note="确认幕布与手套后短按 W。未看到舞台交互提示时请手动接管。"
        if index==2 and prefs.plan.combat and prefs.plan.rewards:
            note="本轮进入并确认起点后尝试战斗，按 F8 停止。"
            brief=prefs.plan.combat_summary
        if index==3 and (prefs.plan.combat or prefs.plan.souvenir):
            mode="实验 · 辅助操作"
            note=("本轮进场后尝试战斗。" if prefs.plan.combat and prefs.plan.enter else "手动战斗。")+("靠近正前方魔术帽并按 F。" if prefs.plan.souvenir else "手动靠近魔术帽。")+"领奖需确认。"
        if index==1 and prefs.plan.approach and not prefs.plan.enter:
            note="需启用「进入副本」才能自动靠近舞台。"
        if index==2 and prefs.plan.combat and not prefs.plan.rewards:
            note="需启用「战斗与领奖」才能尝试战斗。"
        if index==3:
            a,b="本性像素领取策略",prefs.plan.payout
            c,d="普通 / 双倍","40 / 80 点"
            if prefs.plan.auto_payout:
                brief=f"{prefs.plan.payout_summary} · 至少 {prefs.plan.threshold} 点"
                note="按进入副本时的余额计算局数，不补充像素。"
                if prefs.plan.coin_first:
                    note+="最后一局自动退出，再核对每日活跃度。"
                if prefs.plan.payout=="普通 40" and prefs.plan.rounds==9:
                    brief=f"普通领取每局 40 点，余额不足 {prefs.plan.threshold} 点时停止。"
            elif prefs.plan.payout!=PAYOUTS[0]:
                note="自动领取未生效。需同时启用进入副本、战斗与领奖和靠近魔术帽。"
        if index in (1,2):
            c=f"最低本性像素（预留 {prefs.plan.reserve}）"
        if not flags[index].get():
            mode="已关闭"
        title_row=tk.Frame(details,bg=BG)
        title_row.pack(fill="x",pady=(0,px(7)))
        label(title_row,"任务详情",11,INK,True,side="left")
        if prefs.plan.account:
            alias=prefs.accounts.get(prefs.plan.account,"待核对")
            tk.Button(title_row,text="账号 · "+alias[:6],bd=0,relief="flat",bg=BG,fg=BLUE,font=(FONT,9),
                      cursor="hand2",command=manage_accounts).pack(side="left",padx=px(6))
        def options():
            if str(selector.cget("state"))!="disabled":
                popup(link,[("从此任务开始执行",lambda:daily_start(False,index)),
                            ("配置设置…",plan_settings)])
        link=tk.Button(title_row,text="更多操作 ▾",bd=0,bg=BG,fg=BLUE,font=(FONT,9),
                       cursor="hand2",command=options)
        link.pack(side="right")
        title="高级设置"
        if prefs.plan.stage_waits[index] or prefs.plan.stage_retries[index]:
            title+=f"  {prefs.plan.wait_seconds(index)} 秒 × {1+prefs.plan.stage_retries[index]}"
        tk.Button(title_row,text=title,bd=0,relief="flat",bg=BG,fg=BLUE,font=(FONT,9),
                  cursor="hand2",command=advanced_settings).pack(side="right",padx=px(10))
        block=panel(details,WHITE,10,fill="x")
        header=tk.Frame(block,bg=WHITE)
        header.pack(fill="x",padx=px(12),pady=px(10))
        label(header,mode,9,BLUE if index!=3 else "#995400",side="right")
        label(header,name,12,INK,True,anchor="w")
        label(block,brief,10,MUTED,anchor="w",padx=px(12),pady=(0,px(10)))
        for k,v in ([(c,d)] if index==0 else [(a,b),(c,d)]):
            tk.Frame(block,bg="#ededed",height=1).pack(fill="x")
            line=tk.Frame(block,bg=WHITE)
            line.pack(fill="x",padx=px(12),pady=px(11))
            label(line,k,10,INK,side="left")
            if index==3 and k==a:
                tk.Button(line,text=v+"  ›",bg=WHITE,fg=BLUE,bd=0,relief="flat",font=(FONT,10),cursor="hand2",
                          command=lambda:plan_settings() if str(selector.cget("state"))!="disabled" else None).pack(side="right")
            elif index in (1,2) and k==c:
                label(line,f"{prefs.plan.threshold} 点",10,MUTED,side="right")
                edit=tk.Button(line,text="调整预留",bd=0,bg=WHITE,fg=BLUE,font=(FONT,9),
                               command=lambda:plan_settings() if str(selector.cget("state"))!="disabled" else None,
                               cursor="hand2")
                edit.pack(side="right",padx=px(8))
            else:
                label(line,v,10,MUTED,side="right")
        if index in (2,3):
            tk.Frame(block,bg="#ededed",height=1).pack(fill="x")
            line=tk.Frame(block,bg=WHITE)
            line.pack(fill="x",padx=px(12),pady=px(6))
            label(line,"战斗策略",10,INK,side="left")
            tk.Button(line,text=prefs.plan.rotation+"  ›",bg=WHITE,fg=BLUE,bd=0,
                      relief="flat",font=(FONT,10),cursor="hand2",command=combat_settings).pack(side="right")
        options_by_step=(
            [("income","先提取一咖舍收益"),("mission_points","领取任务积分"),("claim_activity","满分时尝试领取"),(("defer_activity","未满先打副本，退出后复查") if prefs.plan.defer_activity else ("activity_last","先连战，退出后查活跃度"))],
            [("approach","沿红毯靠近舞台")],
            [("combat","确认起点后尝试战斗")],
            [("souvenir","靠近魔术帽并按 F")])
        for key_name,title in options_by_step[index]:
            inline_option(block,key_name,title,index)
        hint=label(details,note,9,MUTED,anchor="w",pady=(px(11),0))
        hint.configure(wraplength=px(360),justify="left")
    daily_style=ttk.Style(root)
    daily_style.configure("Day.TCheckbutton",background=WHITE)
    daily_style.configure("ActiveDay.TCheckbutton",background="#e7f1fb")
    day_checks=[]
    for i,(name,symbol,*_) in enumerate(tasks+[("完成后",0xe73e)]):
        tile=tk.Frame(tasklist,bg=WHITE,highlightthickness=1,takefocus=True,cursor="hand2",height=px(52))
        tile.pack(fill="x",pady=(0,px(7 if i==3 else 4)))
        tile.pack_propagate(False)
        mark=tk.Frame(tile,width=px(3),bg=WHITE)
        mark.pack(side="left",fill="y",pady=px(10))
        dot=label(tile,"●" if i<4 else "✓",9,MUTED,side="left",padx=px(10))
        dots.append(dot)
        if i<4:
            enabled=ttk.Checkbutton(tile,variable=flags[i],command=lambda n=i:set_step(n))
            enabled.pack(side="right",padx=px(9))
            day_checks.append(enabled)
            buttons.append(enabled)
        else:
            arrow=label(tile,"›",14,MUTED,side="right",padx=px(14))
        text_box=tk.Frame(tile,bg=WHITE)
        text_box.pack(side="left",fill="x",expand=True)
        caption=label(text_box,name,10,INK,anchor="w")
        sub=label(text_box,"",9,MUTED,anchor="w")
        subtitles.append(sub)
        parts=(tile,dot,caption,text_box,sub)+((arrow,) if i==4 else ())+ (mark,)
        tiles.append((tile,parts))
        for item in parts:
            item.bind("<Button-1>",lambda e,n=i:select_task(n))
        tile.bind("<Return>",lambda e,n=i:select_task(n))
        tile.bind("<Down>",lambda e,n=i:move_focus(n,1))
        tile.bind("<Up>",lambda e,n=i:move_focus(n,-1))
        tile.bind("<FocusIn>",lambda e,n=i:select_task(n))
    def change_plan(*_):
        revisions.clear()
        prefs.current=config.get()
        stages.clear()
        for i,key_name in enumerate(STEPS):
            flags[i].set(getattr(prefs.plan,key_name))
        select_task(tile_order()[0])
        recent()
        keys_page.sync_profiles()
        save()
    config.trace_add("write",change_plan)
    select_task(tile_order()[0])

    custom_card=panel(custom,WHITE,18,fill="x")
    label(custom_card,"录制与回放",13,INK,True,anchor="w",padx=12,pady=6)
    inner=ttk.Frame(custom_card,padding=12)
    inner.pack(fill="x")
    refresh=recordings(inner,lambda *args:begin(*args),buttons,prefs)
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
    def run_order(preview,groups,plan,summary):
        begin(preview,(groups,"preview" if preview else "auto"),plan,label_text="任务计划 · "+summary)
    refresh_order=sequence_page(order_page,prefs,save,px,buttons,run_order,timetable)
    if timetable:
        refresh_timers,modify_timer=timer_page(timed_page,prefs,timetable,px)
    else:
        label(timed_page,"无法读取定时数据，请检查本地文件权限。",10,MUTED)
        refresh_timers=lambda:None
        modify_timer=None
    switch("每日任务")
    logbox=panel(box,WHITE,10,fill="both",expand=True,pady=(px(16),0))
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
    def view_history(profile=None):
        dialog=tk.Toplevel(root)
        dialog.title("执行记录")
        dialog.transient(root)
        dialog.geometry(f"{px(785)}x{px(465)}")
        dialog.configure(bg=BG,padx=px(14),pady=px(14))
        label(dialog,"执行记录"+("  ·  "+profile if profile else ""),14,INK,True,anchor="w",pady=(0,10))
        filters=tk.Frame(dialog,bg=BG)
        filters.pack(fill="x",pady=(0,10))
        query=tk.StringVar()
        status_filter=tk.StringVar(value="全部")
        today=tk.BooleanVar()
        label(filters,"搜索",10,side="left",padx=(0,6))
        ttk.Entry(filters,textvariable=query,width=24).pack(side="left")
        ttk.Combobox(filters,textvariable=status_filter,width=10,state="readonly",
                     values=["全部","已结束","预览","待接管","已跳过","超时","已停止","异常","旧记录"]).pack(side="left",padx=10)
        ttk.Checkbutton(filters,text="仅今天",variable=today).pack(side="left")
        records=tk.Listbox(dialog,width=36,bg=WHITE,bd=0,highlightthickness=0,
                           selectbackground="#cce4ff",selectforeground=INK,font=(FONT,10),exportselection=False)
        records.pack(side="left",fill="y",padx=(0,10))
        detail=tk.Text(dialog,width=35,wrap="char",bg=WHITE,bd=0,padx=10,pady=10,font=(FONT,10))
        detail.pack(fill="both",expand=True)
        rows=[]
        paths=[]
        photos=ttk.Button(filters,text="查看截图",state="disabled",command=lambda:run_images.gallery(dialog,list(paths)))
        photos.pack(side="right")
        def display(event=None):
            detail.config(state="normal")
            detail.delete("1.0","end")
            selection=records.curselection()
            paths.clear()
            if selection:
                row=rows[selection[0]]
                paths.extend(run_images.files(history.path.parent,row.get("images")))
                text=row["time"]+"  "+row.get("status","旧记录")+"  "+str(row.get("seconds","—"))+" 秒\n"+row["task"]+"\n\n"+row["log"]
            else:
                text="没有匹配的执行记录。这里保留最近 50 次运行。"
            photos.config(state="normal" if paths else "disabled",text=f"查看截图 ({len(paths)})" if paths else "无截图")
            detail.insert("end",text)
            detail.config(state="disabled")
        def filter_rows(*_):
            rows[:]=history.search(query.get(),status_filter.get(),datetime.now().strftime("%Y-%m-%d") if today.get() else "",profile=profile)
            records.delete(0,"end")
            for row in rows:
                records.insert("end",row["time"][5:16]+"  "+row.get("status","旧记录")+"  "+row["task"])
            if rows:
                records.selection_set(0)
            display()
        for variable in (query,status_filter,today):
            variable.trace_add("write",filter_rows)
        records.bind("<<ListboxSelect>>",display)
        filter_rows()
    def export_log():
        path=filedialog.asksaveasfilename(parent=root,defaultextension=".txt",
            initialfile=datetime.now().strftime("NTE-%Y%m%d-%H%M%S.txt"))
        if path:
            try:
                Path(path).write_text(output.get("1.0","end-1c"),"utf8")
            except OSError as e:
                messagebox.showerror("导出失败",str(e),parent=root)
    button(heading,"执行记录",view_history,WHITE,BLUE,"left")
    button(heading,"导出",export_log,WHITE,BLUE,"left")
    capture_next=tk.BooleanVar(value=False)
    ttk.Checkbutton(heading,text="下次手动内置任务截图",variable=capture_next).pack(side="left",padx=px(6))
    messages=Queue()
    if prefs.warning:
        messages.put(prefs.warning)
    notices=NotificationCenter(root,prefs,ASSETS/"coffee.ico",lambda:str(selector.cget("state"))=="disabled",messages.put)
    notification_page(notify_page,prefs,notices,px,save,preference,button,panel,label)
    overlay=LogOverlay(root)
    viewer=Viewer()
    floating_page(floating,prefs,save,overlay,viewer,px,buttons,show_overlay,button,label,panel,preference)
    session=[]
    session_name=""
    session_profile=None
    def begin(preview,daily=None,plan=None,*,label_text="",scheduled=False,dashboard=False,watch=None,capture=False,profile=None):
        nonlocal session_name,session_profile
        if overlay.editor is not None:
            return "跳过 · 正在调整日志遮罩"
        if str(selector.cget("state"))=="disabled":
            return "跳过 · 已有任务运行"
        if scheduled:
            if root.grab_current() is not None:
                return "跳过 · 正在编辑"
            try:
                handle=find_game()
                if gui.GetForegroundWindow()!=handle or gui.IsIconic(handle):
                    return "跳过 · 游戏未在前台"
            except (Stopped,gui.error) as e:
                return "跳过 · "+str(e)
        try:
            args=initial if daily or watch or capture else [int(v.get()) for v,_,_ in values]
            if any(not lo<=a<=hi for a,(_,lo,hi) in zip(args,values)):
                raise ValueError
        except ValueError:
            messages.put("请输入整数，局数 1–100，保留 0–700，单局上限 1–99")
            return
        vision,task,size=TASKS[choice.get()]
        if not preview and (not daily or daily[1]=="auto") and needs_admin():
            if scheduled:
                return "跳过 · 权限不足"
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
        viewer.minimize()
        overlay.settings=prefs.display
        overlay.enabled=show_overlay.get()
        keymap=prefs.keys.copy()
        threshold=prefs.plan.reserve+40
        overlay.begin(preview,"独立任务" if label_text.startswith("独立任务") else "实时触发" if watch else "每日流程" if daily else "咖啡店营业")
        api.GetAsyncKeyState(key.VK_F8)
        try:
            if not scheduled:
                handle=activate_game()
        except (Stopped,gui.error) as e:
            messages.put(str(e))
            return
        set_running(True)
        if dashboard:
            stages.clear()
            paint()
        session.clear()
        session_profile=profile
        session_name=label_text or (prefs.current if plan else "自定义录制" if daily else "咖啡店")
        session_name+=" · "+("预览" if preview else "录制" if daily and daily[1]=="record" else "执行")
        messages.put(session_name)
        running.config(text="识别预览中" if preview else ("每日任务运行中" if daily else "咖啡店运行中"))
        if label_text.startswith("独立任务") and not preview:
            running.config(text="独立任务运行中")
        if watch:
            live_state.config(text="只读监听中" if preview else "交互监听中")
            running.config(text="实时触发中")
        halt.config(state="normal")
        selector.configure(state="disabled")
        for btn in buttons:
            btn.config(state="disabled")
        images=None
        if capture_next.get() and plan is not None and daily and not scheduled:
            capture_next.set(False)
            images=run_images.RunImages(history.path.parent,messages.put)
            messages.put("本次仅在本机保存游戏截图，最多 180 张，遮挡左下角 UID。可在执行记录查看。")
        last_stage=None
        observations={}
        last_balance=""
        def balance(value):
            nonlocal last_balance
            last_balance=value
        def report(stage,page):
            nonlocal last_stage
            observations.pop(stage,None)
            observations[stage]=page
            if last_stage!=(stage,page):
                messages.put(("recognition",page))
            if dashboard and getattr(plan,STEPS[stage]) and last_stage!=(stage,page):
                messages.put(("stage",stage,page))
            last_stage=(stage,page)
        def worker():
            receipt=RunReceipt()
            started=monotonic()
            outcome="预览" if preview else "已结束"
            try:
                if capture:
                    outcome=capture_test(stop,messages.put,handle)
                    return
                if watch:
                    monitor(watch,threshold,preview,stop,messages.put,handle)
                    return
                if daily:
                    groups,mode=daily
                    account=plan.account if plan else ""
                    if account:
                        messages.put("正在核对游戏账号，尚未发送输入")
                        if "entry" in groups:
                            messages.put("绑定账号的配置不能与进入游戏录制同时运行，请先登录再启动。")
                            outcome="待接管"
                            return
                        try:
                            verify_account(stop,handle,account)
                        except ValueError as exc:
                            messages.put(str(exc))
                            outcome="待接管"
                            return
                        messages.put("账号核对通过 · "+prefs.accounts.get(account,"已绑定"))
                    cd=Cooldowns(prefs.path.parent,account=account) if mode=="auto" and not preview else None
                    if plan is not None:
                        if groups and groups!=["builtin"]:
                            run_daily(groups,mode,stop,messages.put,handle,keymap,cooldowns=cd)
                        if stop.is_set():
                            raise Stopped("用户停止")
                        messages.put("内置流程 · 一咖舍收益" if plan.activity and plan.income else "内置流程 · 探索指南")
                        result=run_builtin(preview,stop,messages.put,handle,images=images,shop_overlay=lambda active:messages.put(("shop_overlay",active)),plan=plan,progress=report,balance=balance,receipt=receipt,cooldowns=cd)
                        if isinstance(result,str) and (not preview or result=="超时"):
                            outcome=result
                        return
                    messages.put("每日流程 · "+{"auto":"执行","record":"录制","preview":"手动预览"}[mode])
                    if run_daily(groups,mode,stop,messages.put,handle,keymap,cooldowns=cd)=="已跳过":
                        outcome="已跳过"
                    return
                messages.put("正在加载识别模型…" if preview else f"自动运行 · 最多 {args[0]} 局，保留 {args[1]}，单局上限 {args[2]}")
                run(vision,task(*args,messages.put),size,preview,stop,messages.put,handle)
            except Stopped as e:
                outcome="已停止"
                messages.put(str(e))
            except Exception as e:
                outcome="异常"
                messages.put(f"执行中止 · {e}")
            finally:
                if receipt.attempts:
                    messages.put(receipt.summary())
                key=None
                if images is not None and images.count:
                    key=images.folder.name
                    messages.put(f"已保存 {images.count} 张截图 · {images.folder}")
                messages.put({"images":key,"outcome":outcome,"seconds":monotonic()-started,"dashboard":dashboard,
                              "receipt":receipt.summary(),
                              "observations":tuple(observations.values()),"balance":last_balance,
                              "finish":plan.finish if dashboard and not preview else FINISH[0]})
        Thread(target=worker,daemon=False).start()
        return "已启动预览" if preview else "已启动执行"
    solo_page(independent,prefs,px,save,buttons,button,panel,label,begin)
    buttons.append(button(bar,"自动运行",lambda:begin(False),BLUE,WHITE))
    buttons.append(button(bar,"识别预览 15 秒",lambda:begin(True),"#d3e3fd","#0842a0"))
    def poll():
        try:
            while True:
                msg=messages.get_nowait()
                if isinstance(msg,dict):
                    try:
                        history.record(session_name,session,msg["outcome"],msg["seconds"],profile=session_profile,images=msg.get("images"))
                    except OSError as e:
                        messages.put("无法保存执行记录 · "+str(e))
                    recent()
                    live_state.config(text="允许指定交互" if prefs.triggers.interactive else "只提示")
                    set_running(False)
                    if msg["dashboard"] and stages:
                        state=msg["outcome"]
                        color={"异常":"#c42b1c","超时":"#c42b1c","待接管":"#a15c00"}.get(state,MUTED)
                        current=next(reversed(stages))
                        stages[current]=(state+" · "+stages[current][0],color)
                        paint()
                    overlay.finish(msg["outcome"])
                    running.config(text="")
                    halt.config(state="disabled")
                    selector.configure(state="readonly")
                    refresh()
                    for btn in buttons:
                        btn.config(state="normal")
                    notices.submit(result_notice(session_name,msg))
                    notices.flush()
                    quick_page.finish(msg["outcome"],msg["seconds"])
                    if msg["finish"]==FINISH[1]:
                        switch("运行日志")
                    elif msg["finish"]==FINISH[2]:
                        view_history()
                elif isinstance(msg,tuple) and msg[0]=="shop_overlay":
                    if overlay.enabled:
                        overlay.shop_mode(msg[1])
                elif isinstance(msg,tuple) and msg[0]=="recognition":
                    overlay.page=msg[1]
                    overlay.refresh_metrics()
                elif isinstance(msg,tuple) and msg[0]=="stage":
                    _,idx,page=msg
                    for k in stages:
                        stages[k]=(stages[k][0],"#107c10")
                    stages.pop(idx,None)
                    stages[idx]=(page,BLUE)
                    paint()
                elif isinstance(msg,tuple):
                    if overlay.enabled:
                        overlay.show(msg)
                else:
                    session.append(datetime.now().strftime("%H:%M:%S  ")+msg)
                    del session[:-100]
                    overlay.append(msg)
                    output.config(state="normal")
                    output.insert("end",datetime.now().strftime("%H:%M:%S    "),"time")
                    output.insert("end",msg+"\n")
                    if int(output.index("end-1c").split(".")[0])>5001:
                        output.delete("1.0","101.0")
                    output.see("end")
                    output.config(state="disabled")
        except Empty:
            root.after(100,poll)
    def dispatch(name,preview,kind="profile"):
        current=Preferences()
        if current.warning or not current.path.exists():
            return "跳过 · 请先保存配置"
        if kind=="tree":
            from quickrun import resolve
            try:
                _,groups,plan,_=resolve(current,"tree:"+name)
            except (ValueError,OSError,KeyError,TypeError) as exc:
                return "跳过 · "+str(exc)
            if prefs.warning:
                return "跳过 · 配置异常"
            return begin(preview,(groups,"preview" if preview else "auto"),plan,
                         label_text="定时计划 · "+name,scheduled=True)
        plan=current.plans.get(name)
        if not plan or not plan.enabled():
            return "跳过 · 配置不可用"
        if prefs.warning:
            return "跳过 · 配置异常"
        return begin(preview,(["builtin"],"preview" if preview else "auto"),plan,
                     label_text="定时运行 · "+name,scheduled=True,profile=name)

    def hot_action(name):
        if name=="stop":
            stop.set()
            return
        if name in ("play","rewind","forward","mute"):
            if not viewer.command(name):
                messages.put("请先打开或恢复攻略小窗。")
            return
        if name.startswith("profile:"):
            target=name.partition(":")[2]
            plan=prefs.plans.get(target)
            if not plan or not plan.enabled():
                messages.put("配置不可用或没有启用任务 · "+target)
                return
            text=f"执行配置「{target}」？\n不会切换当前配置。按 F8 停止。"
            if plan.auto_payout:
                text+="\n将消耗本性像素 · "+plan.payout_summary
            if messagebox.askokcancel("配置热键",text,parent=root):
                begin(False,(["builtin"],"auto"),plan,label_text=target,dashboard=target==prefs.current,profile=target)
        elif name=="daily":
            if messagebox.askokcancel("每日任务",f"执行当前配置「{prefs.current}」？请确认游戏画面，F8 停止。",parent=root):
                daily_start(False)
        elif name=="preview":
            daily_start(True)
        elif name=="watch":
            start_trigger(True)
        else:
            root.deiconify()
            root.lift()
            if name=="history":
                view_history()
            else:
                switch({"quick":"快速运行","logs":"运行日志","float":"悬浮小窗"}[name])
    keys_page=KeyPage(hotkeys,prefs,px,save,lambda:str(selector.cget("state"))=="disabled",hot_action)

    def tick(previous=None):
        now=datetime.now()
        minute=now.replace(second=0,microsecond=0)
        if previous is not None and previous!=minute:
            try:
                for name,result in timetable.poll(now,dispatch,previous):
                    messages.put("定时运行 · "+name+" · "+result)
                    notices.submit(scheduled_notice(name,result))
                notices.flush()
                if page_title.cget("text")=="定时运行":
                    refresh_timers()
            except (sqlite3.Error,ValueError,OSError) as e:
                messages.put("定时运行暂停本次触发 · "+str(e))
                notices.submit(Notice("异常","定时运行暂停本次触发，请查看运行日志"))
                notices.flush()
        root.after(1000,tick,minute)
    if timetable:
        tick()
    def exit_app():
        stop.set()
        viewer.close()
        root.destroy()
    tray=Tray(root,notices.channel,exit_app,stop.set,switch,messages.put)
    def close_window():
        if root.grab_current() is not None:
            root.grab_current().lift()
        elif prefs.tray:
            tray.hide()
        else:
            exit_app()
    root.protocol("WM_DELETE_WINDOW",close_window)
    poll()
    root.mainloop()

if __name__=="__main__":
    if len(sys.argv)==2 and sys.argv[1]=="--check":
        import numpy as np
        from income import detector
        detector()(np.zeros((720,1280,3),dtype=np.uint8))
        Vision().number(np.zeros((720,1280,3),dtype=np.uint8))
        sys.exit(0)
    main()



