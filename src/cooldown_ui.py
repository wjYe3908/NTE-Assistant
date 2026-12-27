"""Searchable route CD overview for local completion records."""
from datetime import datetime
import sqlite3
import tkinter as tk
from tkinter import ttk,messagebox
from cooldowns import Cooldowns,MODES,ROUTES,route_scopes,signature

BG="#f7f8fa"
BLUE="#0067b8"
FONT="Microsoft YaHei UI"


def show_routes(root,prefs,px,scope="全部路线"):
    try:
        db=Cooldowns(prefs.path.parent)
    except (OSError,sqlite3.Error) as exc:
        messagebox.showerror("路线冷却",str(exc),parent=root)
        return
    scopes=route_scopes(prefs)
    dlg=tk.Toplevel(root,bg=BG,padx=px(20),pady=px(14))
    dlg.title("路线冷却")
    dlg.resizable(False,False)
    dlg.transient(root)
    dlg.grab_set()
    dlg.bind("<Escape>",lambda _:dlg.destroy())
    def row():
        f=tk.Frame(dlg,bg=BG)
        f.pack(fill="x",pady=px(6))
        return f
    def label(parent,text,size=10,color="#242424"):
        w=tk.Label(parent,text=text,bg=BG,fg=color,font=(FONT,size,"bold" if size>10 else "normal"))
        w.pack(side="left")
        return w
    def button(parent,title,fn,primary=False,side="left"):
        w=tk.Button(parent,text=title,command=fn,bg=BLUE if primary else "white",
                    fg="white" if primary else "#202020",font=(FONT,10),padx=px(10),pady=px(5),
                    bd=0,relief="flat",cursor="hand2")
        w.pack(side=side,padx=px(3))
        return w
    header=row()
    label(header,"路线冷却",15)
    count=label(header,"",10,BLUE)
    profiles=dict(prefs.accounts)
    for plan in prefs.plans.values():
        if plan.account:
            profiles.setdefault(plan.account,"待核对 · "+plan.account[:6])
    if profiles:
        account_row=row()
        label(account_row,"完成记录  ")
        chooser=ttk.Combobox(account_row,state="readonly",width=22,values=["共享记录",*profiles.values()])
        ids=["",*profiles]
        key=prefs.plan.account if scope=="配置 · "+prefs.current else ""
        chooser.current(ids.index(key))
        db.account=key
        chooser.pack(side="left")
        label(account_row,"   刷新规则共用，清除只影响选中的账号。",9)
        def switch_account(*_):
            db.account=ids[chooser.current()]
            refresh()
        chooser.bind("<<ComboboxSelected>>",switch_account)
    bar=row()
    choice=ttk.Combobox(bar,state="readonly",width=26,values=list(scopes))
    choice.set(scope if scope in scopes else "全部路线")
    choice.pack(side="left",ipady=px(3))
    label(bar,"    搜索  ")
    query=tk.StringVar()
    search=ttk.Entry(bar,textvariable=query,width=22)
    search.pack(side="left",ipady=px(3))
    only=tk.BooleanVar()
    tk.Checkbutton(bar,text="仅冷却中",variable=only,command=lambda:refresh(),bg=BG,font=(FONT,9)).pack(side="left",padx=px(10))
    button(bar,"刷新",lambda:refresh(),side="right")
    style=ttk.Style(dlg)
    style.configure("Routes.Treeview",rowheight=px(33),font=(FONT,9))
    view=ttk.Treeview(row(),show="headings",columns=("name","mode","last","next","state"),
                      height=7,selectmode="extended",style="Routes.Treeview")
    for k,title,width in (("name","路线",167),("mode","刷新规则",113),("last","上次完成",145),
                          ("next","下次可执行",145),("state","状态",90)):
        view.heading(k,text=title,anchor="w")
        view.column(k,width=px(width),anchor="w")
    view.tag_configure("waiting",foreground="#9d5200",background="#fff6e7")
    view.pack(fill="x")
    status=label(row(),"",9,BLUE)
    rule=row()
    label(rule,"选中路线    ")
    mode=ttk.Combobox(rule,state="readonly",values=MODES,width=11)
    mode.pack(side="left",ipady=px(3))
    mode.current(0)
    value=ttk.Entry(rule,width=9)
    value.pack(side="left",ipady=px(3),padx=px(8))
    units=label(rule,"",9)
    def populate(number=None):
        value.configure(state="normal")
        value.delete(0,"end")
        if mode.get()==MODES[1]:
            value.insert(0,str(number or 60))
            units.config(text="分钟（1–10080）")
        elif mode.get()==MODES[2]:
            h,m=divmod(number if number is not None else 240,60)
            value.insert(0,f"{h:02d}:{m:02d}")
            units.config(text="本地时间（HH:MM）")
        else:
            units.config(text="只记录完成时间")
            value.configure(state="disabled")
    def selection(*_):
        keys=view.selection()
        status.config(text=f"已选 {len(keys)} 项，应用规则会同时修改这些路线。" if keys else "按住 Ctrl 或 Shift 可多选。")
        if len(keys)==1:
            m,v,_,_=db.status(keys[0])
            mode.set(m)
            populate(v)
    def refresh(*_):
        prev=view.selection()
        view.delete(*view.get_children())
        waiting=0
        for key,name in ROUTES.items():
            if key not in scopes[choice.get()] or query.get().strip().casefold() not in name.casefold():
                continue
            m,v,last,when=db.status(key)
            active=bool(when and db.now()<when)
            if only.get() and not active:
                continue
            waiting+=int(active)
            policy=("关闭" if m==MODES[0] else f"每 {v} 分钟" if m==MODES[1] else f"每日 {v//60:02d}:{v%60:02d}")
            state="冷却中" if active else "未录制" if signature(key)=="missing" else "可执行"
            view.insert("","end",iid=key,values=(name,policy,last[5:].replace("T"," ") or "—",
                        when.strftime("%m-%d %H:%M:%S") if when else "—",state),tags=("waiting",) if active else ())
        view.selection_set([key for key in prev if view.exists(key)])
        count.config(text=f"     {len(view.get_children())} 条路线   ·   {waiting} 条冷却中")
        selection()
    def change(action):
        keys=view.get_children() if action=="all" else view.selection()
        if not keys:
            status.config(text="请先选择路线。" if action!="all" else "当前没有可清除的路线。")
            return
        try:
            if action=="save":
                number=0
                if mode.get()==MODES[1]:
                    if not value.get().isdecimal():
                        raise ValueError("请输入间隔分钟数")
                    number=int(value.get())
                elif mode.get()==MODES[2]:
                    time=datetime.strptime(value.get(),"%H:%M")
                    number=time.hour*60+time.minute
                db.configure(keys,mode.get(),number)
            elif messagebox.askyesno("清除完成记录","清除这些路线的完成时间并立即解除冷却？保留刷新规则。\n"+"、".join(ROUTES[k] for k in keys),parent=dlg):
                db.clear(keys)
            else:
                return
            refresh()
            status.config(text=f"已更新 {len(keys)} 条路线。")
        except (ValueError,sqlite3.Error) as exc:
            messagebox.showwarning("路线冷却",str(exc),parent=dlg)
    button(rule,"应用规则",lambda:change("save"),True,"right")
    label(row(),"未绑定的配置共用记录。预览不计入冷却，清除记录不会重置游戏内奖励。",9,"#5a6068")
    footer=row()
    button(footer,"清除选中",lambda:change("clear"))
    button(footer,"清除列表中全部",lambda:change("all"))
    button(footer,"关闭",dlg.destroy,side="right")
    mode.bind("<<ComboboxSelected>>",lambda _:populate())
    choice.bind("<<ComboboxSelected>>",refresh)
    view.bind("<<TreeviewSelect>>",selection)
    query.trace_add("write",refresh)
    populate()
    refresh()
    dlg.update_idletasks()
    dlg.geometry("+%d+%d"%(max(0,root.winfo_rootx()+(root.winfo_width()-dlg.winfo_width())//2),
                           max(0,root.winfo_rooty()+(root.winfo_height()-dlg.winfo_height())//2)))
    return dlg
