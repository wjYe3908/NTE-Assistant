"""Per-task recognition settings for the daily dashboard."""
from dataclasses import replace
import tkinter as tk
from tkinter import ttk,messagebox
from page_wait import STAGE_NAMES
from plans import STEPS,WaitPreset,valid_name

BG="#f7f8fa"
BLUE="#0067b8"
INK="#202124"
MUTED="#586371"
WHITE="#ffffff"
FONT="Microsoft YaHei UI"


def edit_waits(root,prefs,px,index,commit):
    initial=prefs.plan
    library=dict(prefs.wait_library)
    prefix='方案 · '
    dlg=tk.Toplevel(root,bg=BG,padx=px(20),pady=px(16))
    dlg.title("高级设置")
    dlg.transient(root)
    dlg.grab_set()
    dlg.resizable(False,False)
    dlg.bind("<Escape>",lambda _:dlg.destroy())
    def line(bg=BG,pad=6):
        f=tk.Frame(dlg,bg=bg)
        f.pack(fill="x",pady=px(pad))
        return f
    def label(parent,text,size=10,fg=INK,bold=False,**kw):
        return tk.Label(parent,text=text,bg=parent["bg"],font=(FONT,size,"bold" if bold else "normal"),
                        anchor="w",fg=fg,**kw)
    def button(parent,title,fn,side="left",primary=False):
        btn=tk.Button(parent,text=title,command=fn,relief="flat",bd=0,bg=BLUE if primary else WHITE,
                      fg=WHITE if primary else INK,font=(FONT,10),padx=px(13),pady=px(6),
                      cursor="hand2",disabledforeground="#a1a1a1")
        btn.pack(side=side,padx=px(3))
        return btn
    head=line()
    label(head,"高级设置",15,INK,True).pack(side="left")
    label(head,"     "+prefs.current,10,MUTED).pack(side="left")
    label(head,f"配置默认  {initial.timeout} 秒",10,BLUE).pack(side="right")
    label(line(pad=2),"每次操作后等待新画面。识别超时后，可以重新检查当前页面。",10,MUTED).pack(side="left")
    toolbar=line()
    label(toolbar,"共享方案  ",10,INK,True).pack(side="left")
    picker=ttk.Combobox(toolbar,state="readonly",width=18)
    picker.pack(side="left",ipady=px(3))
    usage=label(line(pad=0),"",9,BLUE)
    usage.pack(side="left")
    rows=[]
    selectors=[]
    repeaters=[]
    for i,name in enumerate(("任务","参数来源","等待（秒）","重试次数","允许重选标签","最长等待")):
        if not i:
            header=line(pad=3)
        label(header,name,9,MUTED).grid(row=0,column=i,sticky="w",padx=px(8))
    columns=(117,158,91,87,111,95)
    def layout(f):
        for j,w in enumerate(columns):
            f.columnconfigure(j,minsize=px(w))
    layout(header)
    for n,title in enumerate(STAGE_NAMES):
        f=line("#e8f2fc" if n==index else WHITE,2)
        layout(f)
        custom=tk.StringVar(value="单独设置" if initial.stage_waits[n] else "跟随配置")
        if initial.wait_sources[n]:
            custom.set(prefix+initial.wait_sources[n])
        seconds=tk.StringVar(value=str(initial.wait_seconds(n)))
        retries=tk.StringVar(value=str(initial.stage_retries[n]))
        tabs=tk.BooleanVar(value=n<2 and initial.reselect_tabs[n])
        source=ttk.Combobox(f,textvariable=custom,values=("跟随配置","单独设置"),width=14,state="readonly")
        number=ttk.Spinbox(f,from_=5,to=90,width=6,textvariable=seconds)
        repeat=ttk.Combobox(f,values=(0,1,2),textvariable=retries,width=5,state="readonly")
        check=tk.Checkbutton(f,bg=f["bg"],activebackground=f["bg"],variable=tabs,bd=0) if n<2 else label(f,"—",10,MUTED)
        total=label(f,"",10,BLUE,True)
        title_label=label(f,title,10,INK if getattr(initial,STEPS[n]) else MUTED,n==index)
        for col,w in enumerate((title_label,source,number,repeat,check,total)):
            w.grid(row=0,column=col,sticky="w" if col!=4 else "",padx=px(8),pady=px(13))
        selectors.append(source)
        repeaters.append(repeat)
        rows.append((custom,seconds,retries,tabs,number,check,total))
    note=label(line(),"",9,BLUE)
    note.pack(side="left")
    label(line(pad=1),"仅重选探索指南中的活跃度、材料分类和经验标签。画面变化后停止重选。",9,MUTED).pack(side="left")
    label(line(pad=1),"不会重发进本、领奖或支付操作。战斗时限和结算保护仍生效。",9,MUTED).pack(side="left")
    def settings():
        waits=[]
        attempts=[]
        options=[]
        for n,(custom,seconds,retries,tabs,number,check,total) in enumerate(rows):
            follows=custom.get()=="跟随配置"
            waits.append(0 if follows else int(seconds.get()))
            attempts.append(int(retries.get()))
            if n<2:
                options.append(tabs.get() and attempts[-1]>0)
        links=tuple(row[0].get().removeprefix(prefix) if row[0].get().startswith(prefix) else "" for row in rows)
        return dict(wait_sources=links,stage_waits=tuple(waits),stage_retries=tuple(attempts),reselect_tabs=tuple(options))
    def users(name):
        return [k for k,plan in prefs.plans.items() if k!=prefs.current and name in plan.wait_sources]

    def describe(*_):
        name=picker.get()
        for btn in (modify,remove,assign):
            btn.config(state="normal" if name else "disabled")
        if not name:
            usage.config(text="新建方案后，可在各任务的「参数来源」中引用。")
            return
        ref=library[name]
        linked=users(name)
        if any(r[0].get()==prefix+name for r in rows):
            linked.append(prefs.current)
        detail=f"{ref.seconds} 秒 · 重试 {ref.retries} 次"+(" · 可重选标签" if ref.reselect else "")
        usage.config(text=detail+f"    已关联 {len(linked)} 份配置",wraplength=px(610))

    updating=False
    def update(*_):
        nonlocal updating
        if updating:
            return
        updating=True
        valid=True
        for n,(custom,seconds,retries,tabs,number,check,total) in enumerate(rows):
            follows=custom.get()=="跟随配置"
            item=library.get(custom.get().removeprefix(prefix)) if custom.get().startswith(prefix) else None
            number.configure(state="disabled" if follows or item else "normal")
            repeaters[n].configure(state="disabled" if item else "readonly")
            if item:
                seconds.set(str(item.seconds))
                retries.set(str(item.retries))
                if n<2:
                    tabs.set(item.reselect)
            if follows and seconds.get()!=str(initial.timeout):
                seconds.set(str(initial.timeout))
            count=int(retries.get())
            if n<2:
                check.configure(state="normal" if count and not item else "disabled")
                if not count and tabs.get():
                    tabs.set(False)
            text=seconds.get()
            if not text.isdecimal() or len(text)>2 or not 5<=int(text)<=90:
                total.config(text="5–90 秒",fg="#b42318")
                valid=False
            else:
                total.config(text=f"{int(text)*(1+count)} 秒",fg=BLUE)
        updating=False
        describe()
        apply.config(state="normal" if valid else "disabled")
        note.config(text="单独设置优先于任务计划的共享等待时间。最长等待按单次页面切换估算。" if valid else "等待时间需为 5–90 秒的整数。",fg=BLUE if valid else "#b42318")
    def sync(name=""):
        picker.configure(values=list(library))
        picker.set(name if name in library else next(iter(library),""))
        for selector in selectors:
            selector.configure(values=("跟随配置","单独设置",*(prefix+k for k in library)))
        update()

    def assign_all():
        for source,*_ in rows:
            source.set(prefix+picker.get())

    def delete():
        name=picker.get()
        linked=users(name)
        if linked:
            messagebox.showinfo("仍有配置引用","请先解除以下配置对本方案的引用。\n"+"、".join(linked),parent=dlg)
            return
        if not messagebox.askyesno("删除方案","删除「"+name+"」？当前配置保留已套用的数值。",parent=dlg):
            return
        for source,*_ in rows:
            if source.get()==prefix+name:
                source.set("单独设置")
        del library[name]
        sync()

    def edit(name=""):
        item=library.get(name,WaitPreset(initial.timeout))
        editor=tk.Toplevel(dlg,bg=BG,padx=px(18),pady=px(14))
        editor.title("修改方案" if name else "新建方案")
        editor.transient(dlg)
        editor.grab_set()
        title=tk.StringVar(value=name)
        seconds=tk.StringVar(value=str(item.seconds))
        retries=tk.StringVar(value=str(item.retries))
        tabs=tk.BooleanVar(value=item.reselect)
        for n,(text,var) in enumerate((("方案名称",title),("等待秒数",seconds),("重试次数",retries))):
            f=tk.Frame(editor,bg=BG)
            f.pack(fill="x",pady=px(6))
            label(f,text,width=12).pack(side="left")
            if n:
                w=ttk.Spinbox(f,from_=5 if n==1 else 0,to=90 if n==1 else 2,textvariable=var,width=22)
            else:
                w=ttk.Entry(f,textvariable=var,width=24,state="readonly" if name else "normal")
                w.focus_set()
            w.pack(side="left",ipady=px(3))
        tk.Checkbutton(editor,text="重试时允许重选指南标签",variable=tabs,bg=BG,font=(FONT,10)).pack(anchor="w")
        linked=users(name) if name else []
        hint="同时更新其他配置 · "+"、".join(linked) if linked else "关闭本窗口后，请在高级设置中保存。"
        label(editor,hint,9,MUTED,wraplength=px(350),justify="left").pack(anchor="w",pady=px(8))
        def close():
            editor.destroy()
            dlg.grab_set()
        def accept():
            try:
                key=valid_name(title.get())
                if not name and key in library:
                    raise ValueError("方案名称重复")
                if not seconds.get().isdecimal() or not retries.get().isdecimal():
                    raise ValueError("请填写整数")
                value=WaitPreset(int(seconds.get()),int(retries.get()),tabs.get())
            except ValueError as exc:
                messagebox.showwarning("方案设置",str(exc),parent=editor)
                return
            library[key]=value
            close()
            sync(key)
        editor.protocol("WM_DELETE_WINDOW",close)
        editor.bind("<Escape>",lambda _:close())
        button(editor,"确定",accept,"right",True)
        button(editor,"取消",close,"right")

    button(toolbar,"新建方案",edit)
    modify=button(toolbar,"修改",lambda:edit(picker.get()))
    remove=button(toolbar,"删除",delete)
    assign=button(toolbar,"应用到四项",assign_all,"right")
    picker.bind("<<ComboboxSelected>>",describe)

    def restore():
        for source,seconds,retries,tabs,*_ in rows:
            source.set("跟随配置")
            retries.set("0")
            tabs.set(False)
    def save():
        values=settings()
        replace(initial,**values)
        affected=[k for k,plan in prefs.plans.items() if k!=prefs.current and any(
            key and library.get(key)!=prefs.wait_library.get(key) for key in plan.wait_sources)]
        if affected and not messagebox.askokcancel("更新共享方案","同时更新以下配置的等待和重试设置。\n"+"、".join(affected),parent=dlg):
            return
        if commit(values,library) is not False:
            dlg.destroy()
    footer=line()
    button(footer,"全部恢复默认",restore)
    apply=button(footer,"保存设置",save,"right",True)
    button(footer,"取消",dlg.destroy,"right")
    for values in rows:
        for var in values[:3]:
            var.trace_add("write",update)
    sync(next((k for k in initial.wait_sources if k),""))
    dlg.update_idletasks()
    dlg.geometry("+%d+%d"%(max(0,root.winfo_rootx()+(root.winfo_width()-dlg.winfo_width())//2),
                          max(0,root.winfo_rooty()+(root.winfo_height()-dlg.winfo_height())//2)))
    return dlg
