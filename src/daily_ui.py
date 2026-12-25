import os
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox
from daily import GROUPS,load


def launch_game(dialog):
    from launch import elevated,api
    if elevated(api.GetCurrentProcess()):
        messagebox.showinfo("启动游戏","请从桌面打开游戏，避免继承助手的管理员权限。",parent=dialog)
        return
    try:
        os.startfile(str(Path.home()/"Desktop"/"启动异环.lnk"))
    except OSError:
        messagebox.showinfo("启动游戏","未找到可用的桌面快捷方式「启动异环.lnk」。请手动打开游戏。",parent=dialog)


def recordings(box,start,buttons):
    dialog=box.winfo_toplevel()
    selections={}
    indicators={}
    def submit(mode,group=None):
        groups=[group] if group else [g for g,v in selections.items() if v.get()]
        if not groups:
            messagebox.showinfo("每日流程","请勾选要执行的步骤。",parent=dialog)
            return
        if group:
            text=("只记录标记处的局部图像，保存后替换此任务的旧记录。\n\n"
                  "指向按钮，按住 F9 直到日志确认，再手动点击。\n"
                  "最后指向完成页特有的文字，按住 F10 保存。\n"
                  "F8 取消。不要记录登录凭证、购买、补充或兑换操作。")
            if group=="pixels":
                text+="\n\n硬币记每步先指向副本标题按 F6，再指向按钮按 F9。没有标题的战斗、结算页请手动处理。"
            if not messagebox.askokcancel("录制 · "+GROUPS[group],text,parent=dialog):
                return
        else:
            try:
                counts=[f"{GROUPS[g]}（{len(load(g))-1} 次点击）" for g in groups]
            except Exception as e:
                messagebox.showerror("无法载入任务",str(e),parent=dialog)
                return
            if mode=="auto":
                text=" → ".join(counts)+"\n\n每项执行一次，可能领取奖励或消耗资源。当前不会识别像素余额或费用。请先手动预览核对，运行时保持看护。"
                if not messagebox.askokcancel("确认执行",text,parent=dialog):
                    return
        start(mode=="preview",(groups,mode))

    for g,name in GROUPS.items():
        row=ttk.Frame(box)
        row.pack(fill="x",pady=5)
        selections[g]=tk.BooleanVar(value=False)
        ttk.Checkbutton(row,text=name,variable=selections[g],width=16).pack(side="left")
        indicators[g]=ttk.Label(row)
        indicators[g].pack(side="left",padx=10)
        btn=ttk.Button(row,text="录制",command=lambda group=g:submit("record",group))
        btn.pack(side="right")
        buttons.append(btn)
    ttk.Separator(box).pack(fill="x",pady=12)
    ttk.Label(box,text="支持按钮点击和画面等待。手动预览不会发送点击。\n不支持自动战斗、移动或按余额循环刷取。").pack(anchor="w")
    actions=ttk.Frame(box)
    actions.pack(fill="x",pady=(14,0))
    for title,mode in [("执行所选","auto"),("手动预览","preview")]:
        btn=ttk.Button(actions,text=title,command=lambda m=mode:submit(m))
        btn.pack(side="right",padx=5)
        buttons.append(btn)

    def refresh():
        for group,widget in indicators.items():
            try:
                widget.config(text=f"{len(load(group))-1} 步")
            except Exception:
                widget.config(text="需录制")
    refresh()
    return refresh
