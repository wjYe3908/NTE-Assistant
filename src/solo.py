"""Independent, local task settings. Each launch takes a validated immutable snapshot."""
import tkinter as tk
from tkinter import messagebox, ttk
from plans import ROTATIONS, SOLO_FIELDS, solo_plan


CARDS = {
    "activity": (0xe73e, "每日活跃度", "从大世界或探索指南开始，检查五档奖励。"),
    "travel": (0xe707, "硬币记导航", "从大世界或指南前往魔术舞台，传送后停止。"),
    "enter": (0xe7fc, "硬币记 VI · 进入与战斗", "从舞台或副本选择页开始，默认进入后手动战斗。"),
    "rewards": (0xe719, "挑战结算", "从挑战成功页开始，在选择领取方式前停止。"),
}
OPTIONS = {"timeout":"等待秒数", "reserve":"保留像素", "mission_points":"领取任务积分", "claim_activity":"满分尝试领奖",
           "approach":"靠近舞台", "combat":"辅助战斗", "souvenir":"靠近魔术帽并按 F",
           "rotation":"战斗策略","walk":"接近步数","duration":"战斗上限（秒）"}
BLUE, WHITE, MUTED = "#0067b8", "#ffffff", "#606060"


def solo_page(parent, prefs, px, save, buttons, button, panel, label, launch):
    panes = {}
    def expand(key):
        opened = bool(panes[key][0].winfo_manager())
        for name, (body, arrow) in panes.items():
            if name == key and not opened:
                body.pack(fill="x", padx=px(12), pady=(0,px(6)))
                arrow.config(text="\ue70e")
            else:
                body.pack_forget()
                arrow.config(text="\ue70d")

    def card(key, glyph, title, detail):
        block = panel(parent, WHITE, 10, fill="x", pady=(0,px(6)))
        row = tk.Frame(block, bg=WHITE, height=px(57))
        row.pack(fill="x", padx=px(8))
        row.pack_propagate(False)
        icon = tk.Label(row, text=chr(glyph), font=("Segoe MDL2 Assets",15), bg=WHITE, fg="#202020")
        icon.pack(side="left", padx=(px(2),px(12)))
        arrow = tk.Button(row, text="\ue70d", command=lambda:expand(key), font=("Segoe MDL2 Assets",10),
                          bg=WHITE, relief="flat", bd=0, width=3, cursor="hand2")
        arrow.pack(side="right")
        body = tk.Frame(block, bg=WHITE)
        panes[key] = body, arrow
        controls = {}
        strategy = tk.Frame(body,bg=WHITE)
        def summary(*_):
            if "combat" in controls and controls["combat"].get():
                strategy.pack(fill="x",pady=(px(6),0))
            else:
                strategy.pack_forget()
            active = [OPTIONS[f] for f,v in controls.items() if v.get() is True]
            info.config(text="实验选项已开启 · "+"、".join(active) if active else detail,
                        fg="#995400" if active else MUTED)

        def apply():
            try:
                data = {}
                for field, variable in controls.items():
                    raw = variable.get()
                    if isinstance(raw,str) and field!="rotation":
                        if not raw.isdecimal() or len(raw)>3:
                            raise ValueError(OPTIONS[field]+"应为整数")
                        raw = int(raw)
                    data[field] = raw
                plan = solo_plan(key,data)
            except ValueError as exc:
                messagebox.showwarning(title,str(exc),parent=parent)
                return
            if data != prefs.solo[key]:
                old = prefs.solo[key]
                prefs.solo[key] = data
                if save() is False:
                    prefs.solo[key] = old
                    return
            return plan

        def run(preview):
            plan = apply()
            if plan is None:
                return
            active = [OPTIONS[f] for f in controls if getattr(plan,f) is True]
            lines = [detail]
            if key in ("travel","enter"):
                lines.append(f"进入前检查余额不少于 {plan.threshold} 点，按单次 40 点计算。")
            if active:
                lines.append("实验选项已开启 · "+"、".join(active))
            if plan.combat:
                lines.append(f"本轮确认进入后 · {plan.combat_summary}。")
            if not preview and (active or key=="enter"):
                if not messagebox.askokcancel(title,"\n".join(lines),parent=parent):
                    return
            launch(preview,(["builtin"],"preview" if preview else "auto"),plan,
                   label_text="独立任务 · "+title)

        buttons.append(button(row,"启动",lambda:run(False),BLUE,WHITE))
        buttons.append(button(row,"预览",lambda:run(True),"#f1f5fa",BLUE))
        header = tk.Frame(row,bg=WHITE)
        header.pack(side="left",fill="x",expand=True)
        name = label(header,title,10,"#202020",True,anchor="w")
        info = label(header,detail,9,MUTED,anchor="w",pady=(px(3),0))
        for item in (header,name,info,icon):
            item.config(cursor="hand2")
            item.bind("<Button-1>",lambda _:expand(key))

        tk.Frame(body,bg="#eeeeee",height=1).pack(fill="x",pady=px(5))
        fields = tk.Frame(body,bg=WHITE)
        fields.pack(fill="x")
        defaults = solo_plan(key,{})
        for field in SOLO_FIELDS[key]:
            value = prefs.solo[key].get(field,getattr(defaults,field))
            if type(value) is bool:
                variable = tk.BooleanVar(value=value)
                tk.Checkbutton(fields,text=OPTIONS[field],variable=variable,bg=WHITE,activebackground=WHITE,
                               font=("Microsoft YaHei UI",9)).pack(side="left",padx=px(4))
            elif field=="rotation":
                variable = tk.StringVar(value=value)
                label(strategy,OPTIONS[field],9,MUTED,side="left",padx=px(4))
                ttk.Combobox(strategy,textvariable=variable,values=list(ROTATIONS),state="readonly",
                             width=13).pack(side="left",padx=px(4))
            else:
                variable = tk.StringVar(value=str(value))
                line = strategy if field in ("walk","duration") else fields
                label(line,OPTIONS[field],9,MUTED,side="left",padx=px(4))
                lo,hi = {"walk":(0,3),"reserve":(0,320)}.get(field,(5,90))
                ttk.Spinbox(line,from_=lo,to=hi,textvariable=variable,width=5).pack(side="left",padx=px(4))
            controls[field] = variable
            if type(value) is bool:
                variable.trace_add("write",summary)
        summary()
        def reset():
            for field,var in controls.items():
                var.set(getattr(defaults,field))
            apply()
        button(fields,"保存",apply,"#f1f5fa",BLUE)
        button(fields,"恢复默认",reset,WHITE,MUTED)

    for key, spec in CARDS.items():
        card(key,*spec)
    expand("enter")
