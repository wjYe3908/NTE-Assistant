"""Shortcut definitions and opt-in Windows hotkeys. No keyboard hooks."""
import ctypes
from collections import deque
from ctypes import wintypes
import tkinter as tk
from tkinter import ttk,messagebox
import win32gui
import win32api


DEFAULTS={
    "preview":("每日任务","识别预览","Ctrl+P"),
    "daily":("每日任务","执行当前每日配置",""),
    "watch":("每日任务","启动只读监听",""),
    "stop":("任务控制","附加停止键",""),
    "quick":("窗口导航","快速运行","Ctrl+K"),
    "logs":("窗口导航","运行日志","Ctrl+L"),
    "history":("窗口导航","执行记录","Ctrl+H"),
    "float":("窗口导航","悬浮小窗",""),
    "play":("攻略视频","播放或暂停",""),
    "rewind":("攻略视频","后退 5 秒",""),
    "forward":("攻略视频","前进 5 秒",""),
    "mute":("攻略视频","切换静音",""),
    "anchor":("自定义录制","标记硬币记副本标题","F6"),
    "mark":("自定义录制","标记目标按钮","F9"),
    "end":("自定义录制","标记完成画面并保存","F10"),
}
FIXED={"panic":("任务控制","停止任务或取消录制","F8"),
       "copy":("任务树","复制子树","Ctrl+C"),"paste":("任务树","粘贴","Ctrl+V"),
       "undo":("任务树","撤销","Ctrl+Z"),"redo":("任务树","重做","Ctrl+Y")}
RECORD={"anchor","mark","end"}
FUNCTIONS={"F"+str(i):111+i for i in range(2,13) if i!=8}
RESERVED={v[2] for v in FIXED.values()}|{"Ctrl+A","Ctrl+X","Ctrl+S","Ctrl+W","Alt+F4","Ctrl+F4"}
MODS={"Ctrl":2,"Alt":1,"Shift":4}


def parse(value):
    if not isinstance(value,str) or value in RESERVED:
        raise ValueError("该组合键已保留，请换一个。")
    *mods,key=value.split("+")
    if mods!=[m for m in MODS if m in mods]:
        raise ValueError("请按 Ctrl、Alt、Shift 的顺序组合。")
    if key in FUNCTIONS:
        code=FUNCTIONS[key]
    elif len(key)==1 and key in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789" and ("Ctrl" in mods or "Alt" in mods):
        code=ord(key)
    else:
        raise ValueError("请选择功能键，或 Ctrl / Alt 加字母或数字。")
    return sum(MODS[m] for m in mods),code


def shortcuts(profiles):
    return {**DEFAULTS,**{"profile:"+name:("每日配置",name,"") for name in profiles}}


def validated(data,profiles=()):
    available=shortcuts(profiles)
    if not isinstance(data,dict) or not data.keys()<=available.keys():
        raise ValueError("快捷键配置无效")
    used={}
    result={}
    for name,(_,title,default) in available.items():
        entry=data.get(name,["录制" if name in RECORD else "窗口",default])
        if not isinstance(entry,(list,tuple)) or len(entry)!=2:
            raise ValueError("快捷键配置无效")
        mode,key=entry
        if name in RECORD:
            if mode!="录制" or not isinstance(key,str) or key not in FUNCTIONS:
                raise ValueError("录制按键须为 F2–F12，F8 固定用于停止。")
        elif mode not in ("窗口","全局") or not isinstance(key,str):
            raise ValueError("快捷键类型无效")
        if key:
            parse(key)
            if key in used:
                raise ValueError(f"{key} 已分配给「{used[key]}」，与「{title}」冲突。")
            used[key]=title
        if key or name in DEFAULTS:
            result[name]=(mode,key)
    return result


class GlobalKeys:
    def __init__(self,root,callback):
        self.actions={}
        self.next_id=100
        self.root=root
        self.queue=deque(maxlen=16)
        self.callback=callback
        self.user=ctypes.WinDLL("user32",use_last_error=True)
        self.user.RegisterHotKey.argtypes=[wintypes.HWND,ctypes.c_int,ctypes.c_uint,ctypes.c_uint]
        self.user.UnregisterHotKey.argtypes=[wintypes.HWND,ctypes.c_int]
        wc=win32gui.WNDCLASS()
        wc.hInstance=win32api.GetModuleHandle(None)
        wc.lpszClassName="CoffeeAssistantHotkeys"+str(id(self))
        wc.lpfnWndProc={0x0312:self.receive}
        self.wc=wc
        win32gui.RegisterClass(wc)
        self.hwnd=win32gui.CreateWindow(wc.lpszClassName,"",0,0,0,0,0,-3,0,wc.hInstance,None)

        self.timer=root.after(40,self.drain)

    def drain(self):
        # Never re-enter Tk from the native message callback.
        self.timer=self.root.after(40,self.drain)
        while self.queue:
            ident,action=self.queue.popleft()
            if self.actions.get(ident)==action:
                self.callback(action[0])

    def receive(self,hwnd,msg,ident,param):
        if ident in self.actions:
            action=self.actions[ident]
            mods,code=parse(action[1])
            if param==((code<<16)|mods):
                self.queue.append((ident,action))
        return 0

    def replace(self,bindings):
        wanted={key:name for name,(mode,key) in bindings.items() if mode=="全局" and key}
        old={key:i for i,(_,key) in self.actions.items()}
        new={}
        for key,name in wanted.items():
            if key in old:
                ident=old[key]
            else:
                ident=self.next_id
                self.next_id+=1
                mods,code=parse(key)
                if not self.user.RegisterHotKey(self.hwnd,ident,mods|0x4000,code):
                    for i in new.keys()-self.actions.keys():
                        self.user.UnregisterHotKey(self.hwnd,i)
                    raise ValueError(f"Windows 无法注册 {key}，可能已被其他程序占用。")
            new[ident]=(name,key)
        for ident in self.actions.keys()-new.keys():
            self.user.UnregisterHotKey(self.hwnd,ident)
        self.actions=new

    def close(self):
        if self.hwnd:
            self.root.after_cancel(self.timer)
            self.replace({})
            win32gui.DestroyWindow(self.hwnd)
            win32gui.UnregisterClass(self.wc.lpszClassName,self.wc.hInstance)
            self.hwnd=None


def from_event(event):
    key=event.keysym.upper()
    if key not in FUNCTIONS and len(key)!=1:
        return ""
    return "+".join([name for name,mask in (("Ctrl",4),("Alt",0x20008),("Shift",1))
                     if event.state & mask]+[key])


class KeyPage:
    def __init__(self,parent,prefs,px,save,busy,invoke):
        root=parent.winfo_toplevel()
        self.root=root
        self.prefs=prefs
        self.busy=busy
        self.save=save
        self.invoke=invoke
        self.px=px
        self.global_keys=GlobalKeys(root,self.fire)
        root.bind("<Destroy>",lambda e:self.global_keys.close() if e.widget==root else None,add="+")
        root.bind("<KeyPress>",self.pressed,add="+")
        self.notice=tk.StringVar()
        try:
            self.global_keys.replace(prefs.keys)
        except ValueError as exc:
            self.notice.set(str(exc)+" 本次全局快捷键未启用。")
        bg=parent["bg"]
        header=tk.Frame(parent,bg=bg)
        header.pack(fill="x",pady=(0,px(8)))
        self.query=tk.StringVar()
        tk.Label(header,text="搜索",bg=bg,font=("Microsoft YaHei UI",10)).pack(side="left")
        self.search=ttk.Entry(header,textvariable=self.query,width=22,font=("Microsoft YaHei UI",10))
        self.search.pack(side="left",padx=px(9),ipady=px(3))
        self.search.bind("<Escape>",lambda _:self.query.set(""))
        for title,cmd in [("修改按键",self.edit),("恢复默认",self.reset)]:
            ttk.Button(header,text=title,command=cmd).pack(side="right",padx=px(3))
        self.count=tk.Label(header,bg=bg,fg="#616161")
        self.count.pack(side="left")
        style=ttk.Style(parent)
        style.configure("Shortcut.Treeview",rowheight=px(30),font=("Microsoft YaHei UI",10))
        box=ttk.Frame(parent)
        box.pack(fill="x")
        self.view=ttk.Treeview(box,show="tree headings",columns=("type","key"),height=9,
                               style="Shortcut.Treeview",selectmode="browse")
        for k,title,width in [("#0","功能",332),("type","快捷键类型",152),("key","配置快捷键",176)]:
            self.view.heading(k,text=title,anchor="w")
            self.view.column(k,width=px(width),anchor="w")
        scroll=ttk.Scrollbar(box,command=self.view.yview)
        scroll.pack(side="right",fill="y")
        self.view.configure(yscrollcommand=scroll.set)
        self.view.pack(fill="both",expand=True)
        self.view.tag_configure("group",background="#eff5fa",foreground="#005a9e",font=("Microsoft YaHei UI",10,"bold"))
        self.view.tag_configure("fixed",foreground="#666666")
        self.view.bind("<Double-1>",self.edit)
        self.view.bind("<Return>",self.edit)
        self.query.trace_add("write",lambda *_:self.refresh())
        tk.Label(parent,bg=bg,textvariable=self.notice,fg="#005a9e",anchor="w",font=("Microsoft YaHei UI",9)).pack(fill="x",pady=px(7))
        self.refresh()

    def fire(self,name):
        if name=="stop":
            self.invoke(name)
        elif not self.busy() and self.root.grab_current() is None:
            self.invoke(name)

    def pressed(self,event):
        if self.root.grab_current() is not None:
            return
        combo=from_event(event)
        if combo:
            for name,pair in self.prefs.keys.items():
                if pair==("窗口",combo):
                    self.fire(name)
                    return "break"

    def refresh(self,target=None):
        self.view.delete(*self.view.get_children())
        term=self.query.get().strip().casefold()
        count=0
        for name,(group,title,default) in {**shortcuts(self.prefs.plans),**FIXED}.items():
            mode,key=self.prefs.keys.get(name,("固定" if name in FIXED else "窗口",default))
            if term not in " ".join((group,title,mode,key)).casefold():
                continue
            if not self.view.exists(group):
                self.view.insert("","end",iid=group,text=group,open=True,tags=("group",))
            self.view.insert(group,"end",iid=name,text=title,values=(mode,key or "未设置"),
                             tags=("fixed",) if name in FIXED else ())
            count+=1
        self.count.config(text=f"{count} 项" if count else "没有匹配的功能")
        if target and self.view.exists(target):
            self.view.selection_set(target)
            self.view.see(target)
        if not self.notice.get():
            self.notice.set("双击修改。窗口快捷键只在助手中生效，全局热键在助手运行时生效。F8 始终保留。")

    def apply(self,bindings):
        new=validated(bindings,self.prefs.plans)
        old=self.prefs.keys
        self.global_keys.replace(new)
        self.prefs.keys=new
        if self.save() is False:
            self.prefs.keys=old
            self.global_keys.replace(old)
            raise ValueError("保存失败，已恢复原设置。")
        self.notice.set("已保存，快捷键立即生效。F8 仍可停止任务。")

    def reset(self):
        if self.busy():
            self.notice.set("请先停止任务再改键。")
            return
        if messagebox.askyesno("快捷键","恢复全部快捷键并取消全局注册？",parent=self.root):
            self.apply({})
            self.refresh()

    def sync_profiles(self):
        try:
            self.global_keys.replace(self.prefs.keys)
        except ValueError as exc:
            self.global_keys.replace({})
            self.notice.set(str(exc)+" 全局快捷键未启用。")
        self.refresh()

    def edit(self,event=None,*,binding=None,parent=None):
        if self.busy():
            self.notice.set("请先停止任务再改键。")
            return "break"
        row=binding or (self.view.identify_row(event.y) if event and event.keysym=="??" else next(iter(self.view.selection()),""))
        available=shortcuts(self.prefs.plans)
        if row not in available:
            if row in FIXED:
                self.notice.set("该快捷键固定保留。可另设附加停止键。")
                return "break"
            return
        mode,key=self.prefs.keys.get(row,("窗口",""))
        dlg=tk.Toplevel(parent or self.root)
        dlg.transient(parent or self.root)
        dlg.title("修改快捷键")
        dlg.grab_set()
        dlg.configure(bg="#f9f9f9",padx=self.px(20),pady=self.px(18))
        tk.Label(dlg,text=available[row][1],bg=dlg["bg"],font=("Microsoft YaHei UI",13,"bold")).pack(anchor="w")
        scope=tk.StringVar(value=mode)
        value=tk.StringVar(value=key)
        line=ttk.Frame(dlg)
        line.pack(fill="x",pady=self.px(10))
        for title in (("录制",) if row in RECORD else ("窗口","全局")):
            ttk.Radiobutton(line,text=title,value=title,variable=scope).pack(side="left",padx=10)
        target=ttk.Entry(dlg,textvariable=value,state="readonly",justify="center",font=("Segoe UI",15))
        target.pack(fill="x",ipady=self.px(8))
        note=tk.StringVar(value="按下新的组合键。Esc 取消。F8 保留用于停止。")
        tk.Label(dlg,textvariable=note,bg=dlg["bg"],fg="#555555",wraplength=self.px(360)).pack(pady=self.px(10))
        def capture(e):
            if e.keysym=="Escape":
                dlg.destroy()
            elif e.keysym=="F8":
                note.set("F8 固定用于紧急停止。")
            elif e.keysym=="Return":
                accept()
            else:
                combo=from_event(e)
                if combo:
                    value.set(combo)
            return "break"
        def accept():
            try:
                self.apply({**self.prefs.keys,row:(scope.get(),value.get())})
            except ValueError as exc:
                note.set(str(exc))
                return
            dlg.destroy()
            self.refresh(row)
        target.bind("<KeyPress>",capture)
        scope.trace_add("write",lambda *_:target.focus_set())
        dlg.bind("<Escape>",lambda _:dlg.destroy())
        controls=ttk.Frame(dlg)
        controls.pack(fill="x")
        def clear():
            value.set("")
            target.focus_set()
        if row not in RECORD:
            ttk.Button(controls,text="清除",command=clear).pack(side="left")
        ttk.Button(controls,text="保存",command=accept).pack(side="right")
        ttk.Button(controls,text="取消",command=dlg.destroy).pack(side="right",padx=5)
        target.focus_set()
        return dlg if binding else "break"
