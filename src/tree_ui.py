"""Two-pane editor for named plans and grouped tasks."""
from dataclasses import replace
import tkinter as tk
from tkinter import ttk,messagebox,simpledialog
from daily import GROUPS,load
from cooldown_ui import show_routes
from plans import valid_name
from scheduling import Item,Rules,WEEK
from datetime import date,timedelta
from tasktree import Editor,walk,branch


def encode(path):
    return ".".join(map(str,path))


def decode(value):
    return tuple(map(int,value.split("."))) if value else ()


def sequence_page(parent,prefs,save,px,buttons,execute,timetable=None):
    root=parent.winfo_toplevel()
    editor=Editor(prefs)
    split=ttk.Panedwindow(parent,orient="horizontal",height=px(320))
    split.pack(fill="x")
    left=tk.Frame(split,bg=parent["bg"],width=px(206))
    right=tk.Frame(split,bg=parent["bg"])
    split.add(left,weight=0)
    split.add(right,weight=1)
    left.pack_propagate(False)
    def bar(area,caption):
        top=tk.Frame(area,bg=area["bg"])
        top.pack(fill="x",pady=(0,px(6)))
        tk.Label(top,text=caption,bg=top["bg"],fg="#202020",font=("Microsoft YaHei UI",11,"bold")).pack(side="left")
        return top

    plans_bar=bar(left,"计划")
    tasks_bar=bar(right,"任务")
    strip=tk.Frame(right,bg="#edf5fc",padx=px(9),pady=px(4))
    strip.pack(fill="x")
    rule_text=tk.StringVar()
    tk.Label(strip,textvariable=rule_text,fg="#005a9e",bg=strip["bg"],anchor="w",
             font=("Microsoft YaHei UI",9),width=1).pack(side="left",fill="x",expand=True)
    names=tk.Listbox(left,exportselection=False,bd=0,highlightthickness=1,
        highlightbackground="#dedede",activestyle="none",selectbackground="#d9edff",
        selectforeground="#005a9e",bg="#ffffff",fg="#202020",font=("Microsoft YaHei UI",11))
    names.pack(fill="both",expand=True,padx=(0,px(4)))
    style=ttk.Style(parent)
    style.configure("Tasks.Treeview",rowheight=px(33),font=("Microsoft YaHei UI",10))
    box=ttk.Frame(right)
    box.pack(fill="both",expand=True)
    tree=ttk.Treeview(box,show="tree headings",style="Tasks.Treeview",selectmode="browse",
                      columns=("kind","state","on"),height=6)
    for col,title,width in [("#0","名称",176),("kind","类型",77),("state","执行条件",102),("on","启用",55)]:
        tree.heading(col,text=title,anchor="w")
        tree.column(col,width=px(width),minwidth=px(46),stretch=col=="#0",anchor="w")
    scroll=ttk.Scrollbar(box,orient="vertical",command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y")
    tree.pack(fill="both",expand=True)
    tree.tag_configure("off",foreground="#868686")
    empty=tk.Label(tree,text="选择「添加任务」加入配置、分组或已有计划",bg="white",
                   fg="#666666",font=("Microsoft YaHei UI",9))
    footer=tk.Frame(parent,bg=parent["bg"])
    footer.pack(fill="x",pady=(px(9),0))
    summary=tk.StringVar()
    tk.Label(footer,textvariable=summary,fg="#616161",bg=parent["bg"],font=("Microsoft YaHei UI",9)).pack(side="left")
    last_profiles=[tuple(prefs.plans)]
    def focus():
        selection=tree.selection()
        return decode(selection[0]) if selection else ()

    displayed=[None]
    def redraw(target=()):
        if tuple(prefs.plans)!=last_profiles[0]:
            last_profiles[0]=tuple(prefs.plans)
            editor.reset()
        rule_text.set(editor.name+"   ·   "+(editor.rules.summary or "使用每日配置的设置"))
        names.delete(0,"end")
        for name in prefs.trees:
            names.insert("end","  "+name)
        idx=list(prefs.trees).index(editor.name)
        names.selection_set(idx)
        names.see(idx)
        closed={encode(path) for path,node,_ in walk(editor.items)
                if displayed[0]==editor.name and node.kind=="group" and tree.exists(encode(path))
                and not tree.item(encode(path),"open")}
        displayed[0]=editor.name
        tree.delete(*tree.get_children())
        if not editor.items:
            empty.place(relx=.5,rely=.55,anchor="center")
        else:
            empty.place_forget()
        types={"record":"录制回放","profile":"每日配置","link":"引用计划","group":"任务分组"}
        states={}
        for path,item,active in walk(editor.items):
            if item.kind=="record":
                if item.name not in states:
                    try:
                        states[item.name]=f"{len(load(item.name))-1} 步"
                    except Exception:
                        states[item.name]="需先录制"
                status=states[item.name]
            elif item.kind=="profile":
                status="可用" if item.name in prefs.plans and prefs.plans[item.name].enabled() else "检查配置"
            elif item.kind=="group":
                status=f"{len(item.children)} 项 × {item.repeat}"
            else:
                status=f"{len(prefs.trees[item.name])} 项"
            if item.rules.summary:
                status=item.rules.summary
                if str(date.today().weekday()) not in item.rules.days:
                    status="今日跳过"
            key=encode(path)
            tree.insert(encode(path[:-1]),"end",iid=key,text=item.title,
                        open=key not in closed,tags=() if active else ("off",),
                        values=(types[item.kind],status,"✓" if item.enabled else "—"))
        if target and tree.exists(encode(target)):
            tree.selection_set(encode(target))
            tree.focus(encode(target))
            tree.see(encode(target))
        try:
            _,_,items=editor.compile()
            summary.set(f"展开后 {len(items)} 项   ·   点击启用列切换状态")
        except ValueError as e:
            summary.set(str(e)[:25])

    def edit(operation):
        try:
            path=operation()
        except ValueError as exc:
            messagebox.showinfo("任务计划",str(exc),parent=root)
            return
        save()
        redraw(path or ())

    def select(event):
        sel=names.curselection()
        if sel:
            key=list(prefs.trees)[sel[0]]
            if key!=editor.name:
                edit(lambda:editor.select(key))
    names.bind("<<ListboxSelect>>",select)

    def manage(cmd):
        old=editor.name
        if cmd=="删除":
            if timetable and any(t.kind=="tree" and t.profile==old for _,t,_,_ in timetable.entries()):
                messagebox.showinfo("任务计划","请先修改或删除引用此计划的定时任务。",parent=root)
                return
            if messagebox.askyesno("删除计划",f"删除「{editor.name}」及其全部任务？",parent=root):
                edit(lambda:editor.manage(cmd))
        else:
            initial={"复制":editor.name[:20]+" 副本","重命名":editor.name}.get(cmd,"")
            name=simpledialog.askstring(cmd+"计划","计划名称",initialvalue=initial,parent=root)
            if name is not None:
                edit(lambda:editor.manage(cmd,name))
                if timetable and cmd=="重命名" and editor.name!=old:
                    timetable.rename(old,editor.name,"tree")

    def confirm_move(before,after):
        return messagebox.askokcancel("移动后继承条件会变化",
            f"原位置   {before}\n新位置   {after}\n\n保留任务自身设置，并使用新位置的上级条件？",parent=root)

    def change(cmd,item=None):
        if cmd=="移出" and len(focus())>1:
            edit(lambda:editor.move(focus(),focus()[:-1],into=False,confirm=confirm_move))
            return
        edit(lambda:editor.change(cmd,focus(),item))

    def group(modify=False):
        old=branch(editor.items,focus()[:-1])[focus()[-1]] if modify and focus() else None
        if modify and (not old or old.kind!="group"):
            return
        name=simpledialog.askstring("编辑分组" if old else "添加分组","分组名称",
                                    initialvalue=old.name if old else "",parent=root)
        if name is None:
            return
        count=simpledialog.askinteger("分组设置","整组执行次数（1–10）",initialvalue=old.repeat if old else 1,
                                      minvalue=1,maxvalue=10,parent=root)
        if count is not None:
            def update():
                node=replace(old,name=valid_name(name),repeat=count) if old else Item("group",valid_name(name),repeat=count)
                return editor.change("编辑" if old else "添加",focus(),node)
            edit(update)

    def popup(menu,x,y):
        try:
            menu.tk_popup(x,y)
        finally:
            menu.grab_release()
            menu.destroy()

    def drop(widget,entries):
        menu=tk.Menu(widget,tearoff=False,font=("Microsoft YaHei UI",10))
        for caption,fn in entries:
            menu.add_command(label=caption,command=fn)
        popup(menu,widget.winfo_rootx(),widget.winfo_rooty()+widget.winfo_height())

    def add():
        choices=[("配置 · "+name,lambda n=name:change("添加",Item("profile",n))) for name in prefs.plans]
        choices.append(("添加分组…",group))
        choices.extend(("引用 · "+name,lambda n=name:change("添加",Item("link",n))) for name in prefs.trees if name!=editor.name)
        choices.extend(("录制 · "+title,lambda k=key:change("添加",Item("record",k))) for key,title in GROUPS.items())
        drop(add_btn,choices)

    def run(preview,here=False):
        if str(add_btn.cget("state"))=="disabled":
            return
        try:
            if here and not focus():
                raise ValueError("请先选择一项。")
            records,plan,items=editor.compile(focus() if here else ())
            for key in set(records):
                load(key)
        except Exception as exc:
            messagebox.showinfo("任务计划",str(exc),parent=root)
            return
        text=" → ".join(i.title for i in items[:10])
        if len(items)>10:
            text+=f" … 共 {len(items)} 项"
        if plan:
            text+=f"\n预留 {plan.reserve} 像素 · 页面等待 {plan.timeout} 秒"
            if plan.wait_summary:
                text+="\n高级设置 · "+plan.wait_summary
            if plan.auto_payout:
                text+="\n将消耗本性像素 · "+plan.payout_summary
        if not preview and not messagebox.askokcancel("执行任务计划",text+"\n\n录制回放可能消耗资源，不检查像素余额。请全程看护。",parent=root):
            return
        execute(preview,records,plan,editor.name+" · "+text)

    def settings(path=()):
        node=branch(editor.items,path[:-1])[path[-1]] if path else None
        current=node.rules if node else editor.rules
        dlg=tk.Toplevel(root)
        dlg.title("共享设置" if node else "计划共享设置")
        dlg.transient(root)
        dlg.grab_set()
        bg="#f6f7f9"
        dlg.configure(bg=bg,padx=px(20),pady=px(16))
        bar(dlg,node.title if node else editor.name)
        def hint(text):
            tk.Label(dlg,text=text,bg=bg,fg="#585858",anchor="w",justify="left",
                     font=("Microsoft YaHei UI",9)).pack(fill="x",pady=px(6))
        hint("允许执行的日期  ·  上级计划和分组的日期限制同时生效")
        days=tk.Frame(dlg,bg=bg)
        days.pack(fill="x",pady=px(5))
        flags=[]
        for i,title in enumerate(WEEK):
            v=tk.BooleanVar(value=str(i) in current.days)
            flags.append(v)
            ttk.Checkbutton(days,text=title,variable=v).pack(side="left",expand=True)
        choices=tk.Frame(dlg,bg=bg)
        choices.pack(fill="x",pady=px(6))
        def mark(selected):
            for i,v in enumerate(flags):
                v.set(str(i) in selected)
        for title,selected in (("每天","0123456"),("工作日","01234"),("周末","56")):
            ttk.Button(choices,text=title,command=lambda d=selected:mark(d)).pack(side="left",padx=2)
        fields={}
        if not node or node.kind!="record":
            hint("以下设置仅作用于内置每日配置，留空则继承。")
            for key,title in (("reserve","最低预留像素（0–320）"),("timeout","页面等待秒数（5–90）")):
                line=tk.Frame(dlg,bg="#ffffff",padx=px(10),pady=px(9))
                line.pack(fill="x",pady=1)
                tk.Label(line,text=title,bg="#ffffff",font=("Microsoft YaHei UI",10)).pack(side="left")
                value=getattr(current,key)
                fields[key]=tk.StringVar(value="" if value is None else str(value))
                ttk.Entry(line,textvariable=fields[key],width=9).pack(side="right")
            hint("预留像素取各层最高值。等待时间优先使用最近一层的设置。")
        else:
            hint("录制回放仅检查执行日，不核对像素余额。")
        def reset():
            mark("0123456")
            for field in fields.values():
                field.set("")
        def submit():
            try:
                values={k:v.get().strip() for k,v in fields.items() if v.get().strip()}
                if any(not v.isdecimal() or len(v)>3 for v in values.values()):
                    raise ValueError("请填写范围内的整数，或留空继承。")
                rules=Rules(days="".join(str(i) for i,f in enumerate(flags) if f.get()),
                            **{k:int(v) for k,v in values.items()})
            except ValueError as exc:
                messagebox.showwarning("共享设置",str(exc),parent=dlg)
                return
            dlg.destroy()
            edit(lambda:editor.set_rules(path,rules))
        bottom=tk.Frame(dlg,bg=bg)
        bottom.pack(fill="x",pady=(px(9),0))
        ttk.Button(bottom,text="恢复继承",command=reset).pack(side="left")
        ttk.Button(bottom,text="保存",command=submit).pack(side="right")
        ttk.Button(bottom,text="取消",command=dlg.destroy).pack(side="right",padx=px(5))
        dlg.bind("<Escape>",lambda _:dlg.destroy())

    def inspect_plan(offset=0):
        trace=[]
        error=""
        try:
            editor.compile(trace=trace,day=date.today()+timedelta(days=offset))
        except ValueError as exc:
            error=str(exc)
        dlg=tk.Toplevel(root)
        dlg.title("预览本次执行 · "+editor.name)
        dlg.transient(root)
        dlg.grab_set()
        dlg.configure(bg="#f5f6f8",padx=px(18),pady=px(16))
        enabled=sum(idx is not None for _,_,idx in trace)
        head=bar(dlg,f"计划执行 {enabled} 项    ·    跳过 {len(trace)-enabled} 项或分组")
        dates=[date.today()+timedelta(days=i) for i in range(7)]
        selector=ttk.Combobox(head,state="readonly",width=17,values=[
            ("今天  " if i==0 else "")+d.strftime("%m/%d")+" 周"+WEEK[d.weekday()] for i,d in enumerate(dates)])
        selector.current(offset)
        selector.pack(side="right")
        def simulate(event):
            idx=selector.current()
            dlg.destroy()
            inspect_plan(idx)
        selector.bind("<<ComboboxSelected>>",simulate)
        panel=ttk.Frame(dlg)
        panel.pack(fill="both",expand=True)
        view=ttk.Treeview(panel,columns=("step","name","source","state"),show="headings",
                          style="Tasks.Treeview",height=10)
        for col,title,w in (("step","顺序",56),("name","任务",184),("source","来源 / 轮次",280),("state","检查结果",148)):
            view.heading(col,text=title,anchor="w")
            view.column(col,width=px(w),anchor="w")
        scrollbar=ttk.Scrollbar(panel,command=view.yview)
        scrollbar.pack(side="right",fill="y")
        view.configure(yscrollcommand=scrollbar.set)
        view.pack(fill="both",expand=True)
        view.tag_configure("off",foreground="#777777")
        view.tag_configure("warn",foreground="#a63709")
        checked={}
        paths={}
        for source,node,idx in trace:
            state,tag=("执行日不符" if node.enabled else "已关闭，跳过"),"off"
            detail_text=""
            if idx is not None:
                tag=""
                if node.kind=="record":
                    if node.name not in checked:
                        try:
                            checked[node.name]=f"录制 · {len(load(node.name))-1} 步"
                        except Exception:
                            checked[node.name]=None
                    state=checked[node.name] or "需重新录制"
                    if not checked[node.name]:
                        error=error or "存在无法读取的录制，请先完成录制。"
                        tag="warn"
                elif node.name not in prefs.plans or not prefs.plans[node.name].enabled():
                    state,tag="配置不可用","warn"
                elif idx!=enabled:
                    state,tag="需要放在最后","warn"
                else:
                    effective=node.rules.apply(prefs.plans[node.name])
                    state=f"至少 {effective.threshold} 像素" if effective.enter or effective.travel else "每日配置"
                    detail_text=f"   ·   预留 {effective.reserve} 像素，等待 {effective.timeout} 秒"
            origin=" › ".join(source)
            key=view.insert("","end",values=(idx or "—",node.title,origin,state),tags=(tag,))
            paths[key]=origin+" › "+node.title+detail_text
        detail=tk.StringVar(value="选择任务查看完整路径。此预览不连接游戏。")
        view.bind("<<TreeviewSelect>>",lambda _:detail.set(paths.get(view.focus(),"")))
        tk.Label(dlg,textvariable=detail,anchor="w",wraplength=px(660),bg=dlg["bg"],fg="#565656").pack(fill="x",pady=px(8))
        bottom=tk.Frame(dlg,bg=dlg["bg"])
        bottom.pack(fill="x")
        ttk.Button(bottom,text="关闭",command=dlg.destroy).pack(side="right")
        def start():
            dlg.destroy()
            run(False)
        ttk.Button(bottom,text="开始执行",command=start,state="disabled" if error or offset else "normal").pack(side="right",padx=px(6))
        tk.Label(bottom,text=error or ("未来日期仅供预览，不会安排定时任务。" if offset else "结构检查通过，游戏状态将在运行时核对。"),wraplength=px(448),
                 bg=dlg["bg"],fg="#a63709" if error else "#136b43").pack(side="left")
        dlg.bind("<Escape>",lambda _:dlg.destroy())

    def locate(name,path=()):
        def jump():
            editor.select(name)
            return path
        edit(jump)
        tree.focus_set()

    def plan_actions():
        entries=[(op+"计划",lambda m=op:manage(m)) for op in ("复制","重命名","删除")]
        entries.append(("预览本次执行…",inspect_plan))
        for name,path in editor.references():
            entries.append(("定位引用 · "+name+"  "+encode(tuple(n+1 for n in path)),
                            lambda n=name,p=path:locate(n,p)))
        entries.append(("计划共享设置…",settings))
        entries.append(("查看路线 CD…",lambda:show_routes(root,prefs,px,"计划 · "+editor.name)))
        drop(plan_menu,entries)

    def action(container,title,fn,width=5,side="left"):
        widget=ttk.Button(container,text=title,command=fn,width=width)
        widget.pack(side=side,padx=1)
        buttons.append(widget)
        return widget

    action(strip,"共享设置",settings,10,"right")
    plan_menu=action(plans_bar,"管理 ▾",plan_actions,7,"right")
    action(plans_bar,"新建",lambda:manage("新建"),5,"right")
    add_btn=action(tasks_bar,"添加任务 ▾",add,11)
    for op in ("上移","下移","复制","启停","删除","撤销"):
        action(tasks_bar,op,lambda cmd=op:change(cmd),5)
    action(footer,"预览计划",inspect_plan,9,"right")
    for caption,callback in [("执行计划",lambda:run(False)),("从此执行",lambda:run(False,True)),("手动预览",lambda:run(True))]:
        action(footer,caption,callback,10,"right")

    def open_row(event):
        row=tree.identify_row(event.y)
        if not row or str(add_btn.cget("state"))=="disabled":
            return "break"
        path=decode(row)
        node=branch(editor.items,path[:-1])[path[-1]]
        if node.kind=="link":
            locate(node.name)
            return "break"

    def context(event):
        if str(add_btn.cget("state"))=="disabled":
            return
        row=tree.identify_row(event.y) if event.widget==tree else ""
        tree.focus_set()
        tree.selection_set(row) if row else tree.selection_remove(*tree.selection())
        menu=tk.Menu(tree,tearoff=False,font=("Microsoft YaHei UI",10))
        def command(op,key="",active=True):
            menu.add_command(label=op,command=lambda:change(op),accelerator=key,state="normal" if active else "disabled")
        if row:
            path=decode(row)
            node=branch(editor.items,path[:-1])[path[-1]]
            menu.add_command(label="共享设置…",command=lambda:settings(path))
            if node.kind=="group":
                menu.add_command(label="编辑分组…",command=lambda:group(True))
                command("启用全部子任务")
            if node.kind=="link":
                menu.add_command(label="打开引用计划",command=lambda:locate(node.name))
            menu.add_command(label="从此任务开始运行",command=lambda:run(False,True))
            menu.add_separator()
            command("复制子树","Ctrl+C")
        command("粘贴","Ctrl+V",editor.clip is not None)
        if row:
            for op in ("启停","复制","移出","删除"):
                command(op)
        menu.add_separator()
        command("撤销","Ctrl+Z",bool(editor.history.get(editor.name)))
        command("重做","Ctrl+Y",bool(editor.future.get(editor.name)))
        popup(menu,event.x_root,event.y_root)

    def shortcut(op):
        if str(add_btn.cget("state"))!="disabled":
            change(op)
        return "break"
    for key,op in (("c","复制子树"),("v","粘贴"),("z","撤销"),("y","重做")):
        tree.bind("<Control-"+key+">",lambda event,cmd=op:shortcut(cmd))
    tree.bind("<Double-1>",open_row)
    empty.bind("<Button-3>",context)
    def press(event):
        if str(add_btn.cget("state"))=="disabled":
            return
        tree.drag=tree.identify_row(event.y)
        if tree.drag and tree.identify_column(event.x)=="#3":
            tree.selection_set(tree.drag)
            tree.drag=""
            change("启停")
            return "break"
    def release(event):
        src=getattr(tree,"drag","")
        tree.drag=""
        dst=tree.identify_row(event.y)
        if src and src!=dst and str(add_btn.cget("state"))!="disabled":
            edit(lambda:editor.move(decode(src),decode(dst),confirm=confirm_move))
    tree.bind("<ButtonPress-1>",press)
    tree.bind("<ButtonRelease-1>",release)
    tree.bind("<Button-3>",context)
    redraw()
    return redraw
