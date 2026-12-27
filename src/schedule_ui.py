"""Plan and schedule views shared by the main dashboard."""
from dataclasses import replace
from datetime import datetime,timedelta
import tkinter as tk
from tkinter import ttk,messagebox
from scheduling import Timer,WEEK


def table(parent,columns,px):
    style=ttk.Style(parent)
    style.configure("Plan.Treeview",rowheight=px(32),font=("Microsoft YaHei UI",9))
    style.configure("Plan.Treeview.Heading",font=("Microsoft YaHei UI",9,"bold"))
    view=ttk.Treeview(parent,style="Plan.Treeview",columns=[k for k,_,_ in columns],show="headings",height=7,selectmode="browse")
    for key,title,width in columns:
        view.heading(key,text=title,anchor="w")
        view.column(key,width=px(width),minwidth=px(50),anchor="w")
    scroll=ttk.Scrollbar(parent,orient="vertical",command=view.yview)
    view.config(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y")
    view.pack(fill="both",expand=True)
    return view


def selected(view):
    return int(view.selection()[0]) if view.selection() else -1


def timer_page(parent,prefs,db,px):
    root=parent.winfo_toplevel()
    header=tk.Frame(parent,bg=parent["bg"])
    header.pack(fill="x")
    hint=tk.StringVar()
    tk.Label(header,bg=parent["bg"],fg="#0067b8",font=("Microsoft YaHei UI",10,"bold"),textvariable=hint).pack(side="left")
    pane=ttk.Frame(parent)
    pane.pack(fill="x",pady=px(9))
    view=table(pane,[("status","状态",56),("time","时间",65),("days","日期 / 重复",112),
                     ("name","运行目标",155),("mode","操作",68),("last","上次调度",213)],px)

    detail=tk.StringVar()
    tk.Label(parent,textvariable=detail,anchor="w",bg="#edf5fc",fg="#005a9e",font=("Microsoft YaHei UI",9),
             padx=px(9),pady=px(8)).pack(fill="x",pady=(0,px(6)))
    def selection(event=None):
        item=next((t for i,t,_,_ in db.entries() if i==selected(view)),None)
        if not item:
            detail.set("选择计划查看下一次运行时间。双击可编辑。")
            return
        now=datetime.now()
        when=item.next_time(now)
        next_run=when.strftime("%Y-%m-%d %H:%M") if when else ("暂停" if not item.enabled else "已过期")
        text=f"下次  {next_run}    ·    "+(f"同日 {item.grace} 分钟内补跑" if item.grace else "错过即跳过")
        if item.skip and item.skip>=now.date().isoformat():
            text+="    ·    跳过 "+item.skip
        detail.set(text)
    view.bind("<<TreeviewSelect>>",selection)
    empty=tk.Label(view,text="点击「新建计划」安排每日配置或任务计划",bg="white",fg="#666666",font=("Microsoft YaHei UI",10))
    def refresh(focus=None):
        if focus is None:
            focus=selected(view)
        view.delete(*view.get_children())
        now=datetime.now()
        due=[]
        for i,t,last,result in db.entries():
            when=t.next_time(now)
            state="暂停" if not t.enabled else "启用"
            if t.once and not when:
                state="已触发" if last.startswith(t.once+" "+t.time) else ("已过期" if t.enabled else "暂停")
            label=("计划 · " if t.kind=="tree" else "配置 · ")+t.profile
            view.insert("","end",iid=str(i),values=(state,t.time,t.repeat,
                        label,"预览" if t.preview else "执行",last[5:]+" "+result if last else "尚未运行"))
            if when:
                due.append(when)
        if view.exists(str(focus)):
            view.selection_set(str(focus))
            view.see(str(focus))
        if view.get_children():
            empty.place_forget()
        else:
            empty.place(relx=.5,rely=.56,anchor="center")
        selection()
        hint.set("下次运行  "+min(due).strftime("%m-%d  %H:%M") if due else "暂无启用的定时任务")

    def modify(action,ident=None,owner=None):
        if ident is None:
            ident=selected(view)
        current=next((t for i,t,_,_ in db.entries() if i==ident),None)
        if owner and current and (current.kind!="profile" or current.profile!=prefs.current):
            current=None
        if action=="add":
            soon=datetime.now()+timedelta(minutes=5)
            current=Timer(prefs.current,soon.hour,soon.minute,"0123456")
            ident=None
        elif not current:
            messagebox.showinfo("定时运行","请先选择一条计划。",parent=root)
            return
        if action=="delete":
            if messagebox.askyesno("删除计划",f"删除 {current.time} 的「{current.profile}」？",parent=root):
                db.delete(ident)
                refresh()
            return
        if action=="skip":
            now=datetime.now()
            if current.once or not current.enabled:
                messagebox.showinfo("跳过一次","仅支持启用中的每周任务。单次任务可直接暂停。",parent=root)
                return
            when=current.next_time(now)
            skip="" if current.skip and current.skip+" "+current.time>now.strftime("%Y-%m-%d %H:%M") else when.date().isoformat()
            refresh(db.store(replace(current,skip=skip),ident))
            return
        if action=="toggle":
            if current.once and current.once+" "+current.time<=datetime.now().strftime("%Y-%m-%d %H:%M"):
                messagebox.showinfo("定时运行","请编辑单次任务并设置未来时间。",parent=root)
                return
            db.store(replace(current,enabled=not current.enabled),ident)
            refresh(ident)
            return
        dlg=tk.Toplevel(owner or root)
        dlg.transient(owner or root)
        dlg.title("新建定时任务" if ident is None else "编辑定时任务")
        dlg.resizable(False,False)
        dlg.grab_set()
        box=ttk.Frame(dlg,padding=px(20))
        box.pack()
        def line(text):
            row=ttk.Frame(box)
            row.pack(fill="x",pady=px(7))
            ttk.Label(row,text=text,width=9).pack(side="left")
            return row
        profile=tk.StringVar(value=current.profile)
        kind=tk.StringVar(value=current.kind)
        target=line("运行目标")
        source=ttk.Combobox(target,textvariable=profile,state="readonly",width=25)
        def targets():
            choices=list(prefs.plans if kind.get()=="profile" else prefs.trees)
            source.configure(values=choices)
            if profile.get() not in choices:
                profile.set(choices[0])
        for desc,value in [("每日配置","profile"),("任务计划","tree")]:
            ttk.Radiobutton(target,text=desc,value=value,variable=kind,command=targets).pack(side="left",padx=3)
        source.pack(side="left",padx=6)
        targets()
        if owner:
            for child in target.winfo_children()[1:]:
                child.configure(state="disabled")
        once=tk.BooleanVar(value=bool(current.once))
        date_text=tk.StringVar(value=current.once or (datetime.now()+timedelta(days=1)).date().isoformat())
        frequency=line("频率")
        def frequency_changed():
            for child in days_row.winfo_children()[1:]:
                child.config(state="disabled" if once.get() else "normal")
            date_field.config(state="normal" if once.get() else "disabled")
        for desc,value in [("每周重复",False),("指定日期",True)]:
            ttk.Radiobutton(frequency,text=desc,value=value,variable=once,command=frequency_changed).pack(side="left",padx=3)
        date_field=ttk.Entry(frequency,textvariable=date_text,width=14)
        date_field.pack(side="left",padx=6)
        ttk.Label(frequency,text="年-月-日").pack(side="left")
        time_row=line("当地时间")
        hour=tk.StringVar(value=f"{current.hour:02d}")
        minute=tk.StringVar(value=f"{current.minute:02d}")
        for var,maximum,unit in [(hour,23,"时"),(minute,59,"分")]:
            ttk.Spinbox(time_row,textvariable=var,from_=0,to=maximum,width=4,format="%02.0f").pack(side="left")
            ttk.Label(time_row,text=unit).pack(side="left",padx=5)
        days_row=line("每周")
        days=[tk.BooleanVar(value=str(i) in current.days) for i in range(7)]
        for text,var in zip(WEEK,days):
            ttk.Checkbutton(days_row,text=text,variable=var).pack(side="left",padx=3)
        frequency_changed()
        late=ttk.Combobox(line("错过时"),state="readonly",width=24,
                          values=["跳过","5 分钟内补跑","15 分钟内补跑","30 分钟内补跑"])
        late.current((0,5,15,30).index(current.grace))
        late.pack(side="left")
        mode=line("到时操作")
        preview=tk.BooleanVar(value=current.preview)
        for desc,value in [("识别预览",True),("执行配置",False)]:
            ttk.Radiobutton(mode,text=desc,value=value,variable=preview).pack(side="left",padx=(0,10))
        enabled=tk.BooleanVar(value=current.enabled)
        ttk.Checkbutton(line("状态"),text="启用计划",variable=enabled).pack(side="left")
        ttk.Label(box,text="执行会向前台游戏发送输入。补跑仅限助手持续打开且未跨日。").pack(pady=8)
        def accept():
            try:
                days_value="".join(str(i) for i,x in enumerate(days) if x.get())
                once_value=date_text.get().strip() if once.get() else ""
                if once.get():
                    try:
                        parsed=datetime.strptime(once_value,"%Y-%m-%d")
                        once_value=parsed.date().isoformat()
                    except ValueError:
                        raise ValueError("请填写有效日期，例如 2027-03-01。")
                item=Timer(profile.get(),int(hour.get()),int(minute.get()),
                    "0123456" if once.get() else days_value,preview.get(),enabled.get(),
                    kind.get(),once_value,grace=(0,5,15,30)[late.current()])
                if item.once and not replace(item,enabled=True).next_time(datetime.now()):
                    raise ValueError("请设置未来的日期和时间。")
                if not item.once and (item.time,item.days)==(current.time,current.days):
                    item=replace(item,skip=current.skip)
                if item.kind=="profile" and (item.profile not in prefs.plans or not prefs.plans[item.profile].enabled()):
                    raise ValueError("请选择有启用任务的配置。")
                if item.kind=="tree" and not prefs.trees.get(item.profile):
                    raise ValueError("请选择非空任务计划。")
                if item.enabled and not item.preview and (item.kind=="tree" or item.grace):
                    if not messagebox.askokcancel("确认定时执行","将按触发时的最新配置执行。录制回放可能消耗资源。请确保运行时有人看护。",parent=dlg):
                        return
            except ValueError as e:
                messagebox.showwarning("定时运行",str(e),parent=dlg)
                return
            try:
                prefs.save()
                refresh(db.store(item,ident))
            except OSError as exc:
                messagebox.showerror("无法保存配置",str(exc),parent=dlg)
                return
            dlg.destroy()
        ttk.Button(box,text="保存",command=accept).pack(side="right")
        ttk.Button(box,text="取消",command=dlg.destroy).pack(side="right",padx=6)
        dlg.bind("<Escape>",lambda _:dlg.destroy())
        return dlg

    def upcoming():
        dlg=tk.Toplevel(root)
        dlg.title("未来七天 · 调度预览")
        dlg.transient(root)
        dlg.grab_set()
        dlg.configure(bg="#f9f9f9",padx=px(16),pady=px(16))
        rows=list(db.upcoming(datetime.now()))
        title=f"从今天起七天内共 {len(rows)} 项    ·    {sum(int(r[-1]) for r in rows)} 项时间冲突"
        tk.Label(dlg,text=title,font=("Microsoft YaHei UI",12,"bold"),bg=dlg["bg"]).pack(anchor="w",pady=(0,px(10)))
        box=ttk.Frame(dlg)
        box.pack(fill="both",expand=True)
        grid=table(box,[("date","日期",128),("time","时间",72),("name","运行目标",225),
                        ("mode","操作",75),("state","预计调度",165)],px)
        grid.tag_configure("conflict",foreground="#aa3900")
        for when,i,item,conflict in rows:
            grid.insert("","end",values=(when.strftime("%m-%d")+" 周"+WEEK[when.weekday()],item.time,
                ("计划 · " if item.kind=="tree" else "配置 · ")+item.profile,"预览" if item.preview else "执行",
                "冲突 · 将跳过" if conflict else "按时尝试"),tags=("conflict",) if conflict else ())
        tk.Label(dlg,text="只预览触发时间。实际任务还需核对计划执行日、游戏窗口和运行状态。",
                 bg=dlg["bg"],fg="#616161").pack(anchor="w",pady=px(9))
        ttk.Button(dlg,text="关闭",command=dlg.destroy).pack(side="right")
        dlg.bind("<Escape>",lambda _:dlg.destroy())

    ttk.Button(header,text="七天预览",width=9,command=upcoming).pack(side="right",padx=2)
    for desc,action in [("新建计划","add"),("编辑","edit"),("启用 / 暂停","toggle"),("跳过 / 恢复一次","skip"),("删除","delete")]:
        ttk.Button(header,text=desc,width=max(7,len(desc)+3),command=lambda a=action:modify(a)).pack(side="right",padx=2)
    view.bind("<Double-1>",lambda e:modify("edit") if view.identify_row(e.y) else None)
    tk.Label(parent,bg=parent["bg"],fg="#555555",anchor="w",justify="left",
        text="仅在助手打开、游戏在前台时触发。忙碌或权限不足时跳过。同一分钟只执行一项。").pack(fill="x")
    refresh()
    return refresh,modify

def profile_triggers(root,prefs,db,modify,keys,px):
    name=prefs.current
    binding="profile:"+name
    bg="#f7f8fa"
    dlg=tk.Toplevel(root,bg=bg,padx=px(22),pady=px(18))
    dlg.title("定时与热键")
    dlg.transient(root)
    dlg.resizable(False,False)
    dlg.grab_set()
    def row():
        frame=tk.Frame(dlg,bg=bg)
        frame.pack(fill="x",pady=px(5))
        return frame
    def label(parent,title,size=10,fg="#1a1a1a"):
        w=tk.Label(parent,text=title,font=("Microsoft YaHei UI",size,"bold" if size>10 else "normal"),
                   bg=bg,fg=fg,anchor="w")
        w.pack(side="left")
        return w
    label(row(),name,15)
    line=row()
    label(line,"运行热键",11)
    hot=label(line,"",10,"#005a9e")
    top=row()
    label(top,"定时任务",11)
    count=label(top,"",10,"#606060")
    pane=row()
    view=table(pane,[("state","状态",65),("time","时间",68),("days","重复 / 日期",146),
                     ("mode","操作",70),("next","下次运行",162)],px)
    view.configure(height=5,selectmode="browse")
    actions=row()
    controls=[]
    message=label(row(),"",9,"#555555")
    def state(*_):
        for w in controls:
            w.configure(state="normal" if view.selection() else "disabled")
    def refresh():
        scope,key=keys.prefs.keys.get(binding,("窗口",""))
        hot.config(text="    "+(scope+"  ·  "+key if key else "未设置"))
        old=selected(view)
        view.delete(*view.get_children())
        now=datetime.now()
        for i,t,_,_ in db.entries() if db else ():
            if t.kind!="profile" or t.profile!=name:
                continue
            when=t.next_time(now)
            status="暂停" if not t.enabled else "启用" if when else "已过期"
            view.insert("","end",iid=str(i),values=(status,t.time,t.repeat,"预览" if t.preview else "执行",
                        when.strftime("%m-%d  %H:%M") if when else "—"))
        rows=view.get_children()
        count.config(text=f"    {len(rows)} 项")
        if rows:
            view.selection_set(str(old) if view.exists(str(old)) else rows[0])
        state()
        message.config(text=("定时仅在助手运行且游戏位于前台时触发。热键启动前会询问确认。" if db else "定时数据不可用，仍可设置热键。"))
    def resume(event):
        if event.widget==child[0] and dlg.winfo_exists():
            dlg.grab_set()
            refresh()
    child=[None]
    def edit(action):
        if action=="key":
            target=keys.edit(binding=binding,parent=dlg)
        else:
            target=modify(action,selected(view),dlg)
        if isinstance(target,tk.Toplevel):
            child[0]=target
            target.bind("<Destroy>",resume,add="+")
        else:
            refresh()
    ttk.Button(line,text="修改热键",command=lambda:edit("key")).pack(side="right")
    ttk.Button(top,text="新建定时任务",command=lambda:edit("add"),state="normal" if db else "disabled").pack(side="right")
    for title,action in (("编辑","edit"),("启用 / 暂停","toggle"),("跳过 / 恢复一次","skip"),("删除","delete")):
        btn=ttk.Button(actions,text=title,command=lambda a=action:edit(a))
        btn.pack(side="left",padx=(0,px(5)))
        controls.append(btn)
    view.bind("<<TreeviewSelect>>",state)
    view.bind("<Double-1>",lambda e:edit("edit") if view.identify_row(e.y) else None)
    ttk.Button(actions,text="完成",command=dlg.destroy).pack(side="right")
    dlg.bind("<Escape>",lambda _:dlg.destroy())
    refresh()
    dlg.update_idletasks()
    dlg.geometry("+%d+%d"%(max(0,root.winfo_rootx()+(root.winfo_width()-dlg.winfo_width())//2),
                           max(0,root.winfo_rooty()+(root.winfo_height()-dlg.winfo_height())//2)))
    return dlg
