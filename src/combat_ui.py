"""Data-only combo editor for a single daily profile."""
from dataclasses import replace
import tkinter as tk
from tkinter import ttk
from combat import simulate,ZHENHONG_WALK_SECONDS
from plans import Plan,ROTATIONS,ZHENHONG

BG="#f7f8fa"
BLUE="#0067b8"
INK="#202124"
MUTED="#60656d"
WHITE="#ffffff"


def edit_combat(root,prefs,px,commit):
    initial=prefs.plan
    dlg=tk.Toplevel(root,bg=BG,padx=px(20),pady=px(16))
    dlg.title("战斗策略")
    dlg.transient(root)
    dlg.grab_set()
    dlg.resizable(False,False)
    dlg.bind("<Escape>",lambda _:dlg.destroy())
    font="Microsoft YaHei UI"
    def row(parent,bg=None,pad=4):
        f=tk.Frame(parent,bg=bg or parent["bg"])
        f.pack(fill="x",pady=px(pad))
        return f
    def label(parent,title,size=10,fg=INK,bold=False,side="left"):
        w=tk.Label(parent,text=title,bg=parent["bg"],fg=fg,anchor="w",
                   font=(font,size,"bold" if bold else "normal"))
        w.pack(side=side)
        return w
    def button(parent,title,command,primary=False,side="left"):
        color=BLUE if primary else WHITE
        w=tk.Button(parent,text=title,command=command,relief="flat",bg=color,
                    fg=WHITE if primary else INK,activeforeground=WHITE if primary else BLUE,
                    activebackground=BLUE if primary else "#e7f2fc",font=(font,10),bd=0,
                    padx=px(10),pady=px(5),cursor="hand2",disabledforeground="#aaa")
        w.pack(side=side,padx=px(2))
        return w
    heading=row(dlg)
    label(heading,"战斗策略",15,INK,True)
    label(heading,"    硬币记 VI  /  "+prefs.current,10,MUTED)
    label(heading,"辅助战斗已开启" if initial.combat and initial.enter and initial.rewards else "辅助战斗未生效",9,BLUE,side="right")
    choices=row(dlg)
    label(choices,"动作循环    ",11,INK,True)
    source=ttk.Combobox(choices,state="readonly",values=list(prefs.plans),width=15)
    button(choices,"复制参数",lambda:load(prefs.plans[source.get()]),side="right")
    source.pack(side="right",ipady=px(3))
    source.set(prefs.current)
    label(choices,"从配置  ",9,MUTED,side="right")
    tabs=row(dlg)
    current=[initial.rotation]
    custom=list(initial.combo)
    selected=[0]
    tab_buttons={}
    for title in (*ROTATIONS,"自定义"):
        tab_buttons[title]=button(tabs,title,lambda name=title:choose(name))
    panel=tk.Frame(dlg,bg=WHITE,highlightthickness=1,highlightbackground="#e3e6ea",padx=px(8),pady=px(7))
    panel.pack(fill="x",pady=px(4))
    cells=tk.Frame(panel,bg=WHITE)
    cells.pack(fill="x")
    for n in range(8):
        cells.columnconfigure(n,weight=1,uniform="combo",minsize=px(71))
    for n in (0,1):
        cells.rowconfigure(n,minsize=px(35))
    bar=row(panel)
    tools={}
    for name,op in (("＋ 普攻","普攻"),("＋ E","E"),("＋ Q","Q"),("左移","left"),("右移","right"),("移除","remove")):
        tools[op]=button(bar,name,lambda operation=op:change(operation))
    count=label(bar,"",9,MUTED,side="right")
    label(row(dlg),"战斗限制",11,INK,True)
    limits=row(dlg,WHITE)
    fields={}
    controls={}
    for n,(field,title,lo,hi) in enumerate((("walk","进场前进步数",0,3),("duration","战斗时限（秒）",5,90),
            ("attack_limit","动作上限",1,120),("e_interval","E 间隔（秒）",0,90),("q_interval","Q 间隔（秒）",0,90))):
        v=tk.StringVar(value=str(getattr(initial,field)))
        fields[field]=v
        slot=tk.Frame(limits,bg=WHITE,padx=px(9),pady=px(7))
        slot.pack(side="left",expand=True,fill="x")
        tk.Label(slot,text=title,bg=WHITE,fg=MUTED,font=(font,9)).pack(anchor="w")
        controls[field]=ttk.Spinbox(slot,from_=lo,to=hi,textvariable=v,width=7,font=(font,10))
        controls[field].pack(fill="x",pady=px(3))
    summary=label(row(dlg),"",10,BLUE,True)
    preview=label(row(dlg,pad=0),"",10,INK)
    hint=label(row(dlg),"试算按每 0.6 秒一步。技能间隔内改用普攻，0 表示不限制。实际速度取决于画面识别。",9,MUTED)
    original_hint=hint.cget("text")
    def values():
        return dict(rotation=current[0],combo=tuple(custom),**{k:int(v.get()) for k,v in fields.items()})
    def update(*_):
        try:
            if not all(v.get().isdecimal() and len(v.get())<=3 for v in fields.values()):
                raise ValueError("参数请填写整数")
            plan=replace(initial,**values())
            fixed=plan.rotation==ZHENHONG
            for field in ("walk","e_interval","q_interval"):
                controls[field].configure(state="disabled" if fixed else "normal")
            hint.config(text="请先让 3 号位真红上场。此策略不切人、不放 Q，修改连招会创建自定义循环。" if fixed else original_hint)
            if fixed:
                summary.config(text=plan.combat_summary,fg=BLUE)
                preview.config(text=f"核对头像 → 按住 W {ZHENHONG_WALK_SECONDS} 秒 → E → 持续普攻 → 战斗结束后停止")
                apply.config(state="normal")
                return
            timeline=simulate(plan)
            actions=[k for _,k in timeline]
            summary.config(text=f"离线试算   ·   普攻 {actions.count('普攻')} 次    E {actions.count('E')} 次    Q {actions.count('Q')} 次    末次动作 {timeline[-1][0]:g} 秒",fg=BLUE)
            preview.config(text=" → ".join(actions[:10])+(" → …" if len(actions)>10 else ""))
            apply.config(state="normal")
        except ValueError as exc:
            summary.config(text=str(exc),fg="#b42318")
            preview.config(text="请修正后再保存")
            apply.config(state="disabled")
    def draw():
        for widget in cells.winfo_children():
            widget.destroy()
        keys=ROTATIONS.get(current[0],custom)
        for title,w in tab_buttons.items():
            active=title==current[0]
            w.config(bg="#dbeefe" if active else WHITE,fg=BLUE if active else INK)
        for i,key in enumerate(keys):
            active=i==selected[0]
            cell=tk.Button(cells,text=f"{i+1}  {key}",command=lambda n=i:select(n),
                font=(font,9),bg=BLUE if active else "#eff4fa",fg=WHITE if active else INK,
                bd=0,cursor="hand2",relief="flat")
            cell.grid(row=i//8,column=i%8,padx=px(2),pady=px(2),sticky="nsew")
        for op,w in tools.items():
            disabled={"left":selected[0]==0,"right":selected[0]==len(keys)-1,"remove":len(keys)==1}.get(op,len(keys)>=16)
            w.configure(state="disabled" if disabled else "normal")
        count.config(text=f"{len(keys)} / 16")
        update()
    def select(n):
        selected[0]=n
        draw()
    def choose(title):
        current[0]=title
        select(0)
    def change(op):
        custom[:]=ROTATIONS.get(current[0],custom)
        current[0]="自定义"
        n=selected[0]
        if op=="remove":
            custom.pop(n)
            n=min(n,len(custom)-1)
        elif op in ("left","right"):
            dest=n+(-1 if op=="left" else 1)
            custom[n],custom[dest]=custom[dest],custom[n]
            n=dest
        else:
            n+=1
            custom.insert(n,op)
        select(n)
    def load(plan):
        custom[:]=plan.combo
        for k,v in fields.items():
            v.set(str(getattr(plan,k)))
        choose(plan.rotation)
    def save():
        if commit(values()) is not False:
            dlg.destroy()
    footer=row(dlg)
    button(footer,"恢复默认",lambda:load(Plan(rotation=ZHENHONG)))
    apply=button(footer,"保存策略",save,True,"right")
    button(footer,"取消",dlg.destroy,side="right")
    for var in fields.values():
        var.trace_add("write",update)
    draw()
    dlg.update_idletasks()
    dlg.geometry("+%d+%d"%(max(0,root.winfo_rootx()+(root.winfo_width()-dlg.winfo_width())//2),
                          max(0,root.winfo_rooty()+(root.winfo_height()-dlg.winfo_height())//2)))
    return dlg
