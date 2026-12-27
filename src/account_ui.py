"""Bind a daily profile to a local UID fingerprint. No login automation."""
import tkinter as tk
from tkinter import ttk,messagebox
from accounts import fingerprint, detect_current
from threading import Event, Thread
from queue import Queue
from runtime import activate_game, Stopped
from plans import valid_name

BG="#f7f8fa"
BLUE="#0067b8"
FONT="Microsoft YaHei UI"


def account_editor(root,prefs,px,commit):
    dlg=tk.Toplevel(root,bg=BG,padx=px(22),pady=px(16))
    dlg.title("管理账号")
    dlg.transient(root)
    dlg.grab_set()
    dlg.resizable(False,False)
    dlg.bind("<Escape>",lambda _:dlg.destroy())
    accounts=dict(prefs.accounts)
    for plan in prefs.plans.values():
        if plan.account:
            accounts.setdefault(plan.account,"待核对 · "+plan.account[:6])
    def row():
        f=tk.Frame(dlg,bg=BG)
        f.pack(fill="x",pady=px(6))
        return f
    def label(f,title,size=10,color="#242424"):
        w=tk.Label(f,text=title,font=(FONT,size,"bold" if size>10 else "normal"),fg=color,bg=BG,
                   anchor="w",justify="left",wraplength=px(510))
        w.pack(side="left")
        return w
    def button(f,title,fn,side="left",primary=False):
        w=tk.Button(f,text=title,command=fn,relief="flat",bd=0,bg=BLUE if primary else "white",
                    fg="white" if primary else "#202020",font=(FONT,10),padx=px(10),pady=px(5),cursor="hand2")
        w.pack(side=side,padx=px(3))
        return w
    label(row(),"运行账号   /   "+prefs.current,14)
    label(row(),"选择本配置启动时要核对的账号。请在游戏中自行登录，并确保左下角 UID 可见。",9,"#555555")
    style=ttk.Style(dlg)
    style.configure("Account.Treeview",rowheight=px(32),font=(FONT,10))
    pane=row()
    view=ttk.Treeview(pane,columns=("alias","scope","count"),show="headings",selectmode="browse",
                      height=5,style="Account.Treeview")
    for k,title,width in (("alias","账号备注",205),("scope","冷却记录",161),("count","已绑定配置",120)):
        view.heading(k,text=title,anchor="w")
        view.column(k,width=px(width))
    scroll=ttk.Scrollbar(pane,command=view.yview)
    view.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y")
    view.pack(side="left",fill="x",expand=True)
    hint=label(row(),"",9,BLUE)
    def chosen():
        key=next(iter(view.selection()),"shared")
        return "" if key=="shared" else key
    def selected(*_):
        key=chosen()
        hint.config(text="待保存    ·    "+accounts.get(key,"不核对 UID，使用共享冷却记录"))
    def refresh(target):
        view.delete(*view.get_children())
        for key,title in [("","不绑定账号"),*accounts.items()]:
            count=sum(plan.account==key for plan in prefs.plans.values())
            view.insert("","end",iid=key or "shared",values=(title,"按 UID 隔离" if key else "共享",f"{count} 份"))
        view.selection_set(target or "shared")
        view.see(target or "shared")
        selected()
    view.bind("<<TreeviewSelect>>",selected)
    inputs=row()
    label(inputs,"备注  ")
    alias=ttk.Entry(inputs,width=14)
    alias.pack(side="left",ipady=px(4))
    label(inputs,"    UID  ")
    uid=ttk.Entry(inputs,width=18,show="•")
    uid.pack(side="left",ipady=px(4))
    def add():
        try:
            name=valid_name(alias.get())
            key=fingerprint(uid.get().strip())
            if name.isdecimal() or uid.get().strip() in name:
                raise ValueError("请使用不含 UID 的备注")
            if name in accounts.values() and accounts.get(key)!=name:
                raise ValueError("已有同名账号，请更换备注")
        except ValueError as exc:
            messagebox.showinfo("账号",str(exc),parent=dlg)
            return
        accounts[key]=name
        uid.delete(0,"end")
        alias.delete(0,"end")
        refresh(key)
    button(inputs,"添加或更新",add,"right")
    scan_row=row()
    stop=Event()
    dlg.bind("<Destroy>",lambda e:stop.set() if e.widget==dlg else None,add="+")
    def scan():
        if uid.get() or alias.get():
            status.config(text="请先添加手动输入的账号或清空输入框")
            return
        try:
            handle=activate_game()
        except Exception:
            status.config(text="请先打开异环并选择游戏窗口")
            return
        results=Queue()
        status.config(text="正在读取左下角 UID，请保持游戏在前台…")
        buttons=[w for r in dlg.winfo_children() for w in r.winfo_children() if isinstance(w,tk.Button)]
        for w in [*buttons,alias,uid]:
            w.config(state="disabled")
        def worker():
            try:
                results.put(detect_current(stop,handle))
            except (ValueError,Stopped) as exc:
                results.put(str(exc))
            except Exception:
                results.put("读取失败，请检查游戏画面或手动输入")
        def check():
            if results.empty():
                dlg.after(80,check)
                return
            for w in [*buttons,alias,uid]:
                w.config(state="normal")
            result=results.get()
            dlg.lift()
            if isinstance(result,str):
                status.config(text=result)
                return
            key,tail=result
            if key not in accounts:
                i=1
                while f"游戏账号 {i}" in accounts.values():
                    i+=1
                accounts[key]=f"游戏账号 {i}"
            refresh(key)
            status.config(text=f"已识别 UID 尾号 {tail}，请核对并保存选择")
        Thread(target=worker,daemon=True).start()
        dlg.after(80,check)
    button(scan_row,"从游戏读取",scan)
    status=label(scan_row,"仅识别当前账号，不会发送游戏按键",9,"#555555")
    status.config(wraplength=px(360))
    label(row(),"只保存备注和 UID 校验值，不保存原始 UID 或截图。移除备注后保留历史冷却记录。",9,"#555555")
    footer=row()
    def remove():
        key=chosen()
        if not key:
            return
        if any(p.account==key and name!=prefs.current for name,p in prefs.plans.items()):
            messagebox.showinfo("仍在使用","请先解除其他配置对该账号的绑定。",parent=dlg)
            return
        accounts.pop(key)
        refresh("")
    def save():
        if uid.get() or alias.get():
            messagebox.showinfo("尚未添加","请先添加账号，或清空输入框。",parent=dlg)
            return
        if prefs.plan.account and not chosen() and not messagebox.askyesno("解除绑定","此配置将不再核对账号，定时任务也会使用共享记录。确认解除？",parent=dlg):
            return
        if commit(accounts,chosen()) is not False:
            dlg.destroy()
    button(footer,"移除账号",remove)
    button(footer,"保存选择",save,"right",True)
    button(footer,"取消",dlg.destroy,"right")
    refresh(prefs.plan.account)
    dlg.update_idletasks()
    dlg.geometry("+%d+%d"%(max(0,root.winfo_rootx()+(root.winfo_width()-dlg.winfo_width())//2),
                            max(0,root.winfo_rooty()+(root.winfo_height()-dlg.winfo_height())//2)))
    return dlg
