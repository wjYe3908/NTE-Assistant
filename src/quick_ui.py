"""Keyboard-accessible quick run browser, with four results per page."""
import tkinter as tk
from tkinter import messagebox,ttk
from scheduling import Rules
from quickrun import catalog,results,resolve

BLUE="#0067b8"
INK="#202020"
MUTED="#656565"
WHITE="#ffffff"
FONT="Microsoft YaHei UI"


class QuickPage:
    def __init__(self,parent,db,px,save,launch,busy,stop,history):
        self.parent=parent
        self.db=db
        self.save=save
        self.launch=launch
        self.busy=busy
        self.stop=stop
        self.history=history
        self.px=px
        self.items={}
        self.visible=[]
        self.index=0
        self.category="全部"
        self.drawer=None
        self.active=None
        self.last=None
        self.query=tk.StringVar()
        bg=parent["bg"]
        top=tk.Frame(parent,bg=bg)
        top.pack(fill="x",pady=(0,px(8)))
        self.button(top,"执行记录",history).pack(side="right",padx=(px(10),0))
        search=tk.Frame(top,bg=WHITE,highlightbackground="#cbcbcb",highlightthickness=1)
        search.pack(fill="x",expand=True)
        tk.Label(search,text=chr(0xe721),font=("Segoe MDL2 Assets",12),bg=WHITE,fg=MUTED).pack(side="left",padx=px(10))
        self.button(search,"清空",self.clear).pack(side="right")
        self.entry=tk.Entry(search,relief="flat",bg=WHITE,font=(FONT,11),textvariable=self.query)
        self.entry.pack(side="left",fill="x",expand=True,ipady=px(6))
        self.hint=tk.Label(self.entry,text="搜索副本、活跃度、每日配置、任务计划或录制",bg=WHITE,fg="#767676",font=(FONT,10),cursor="xterm")
        self.hint.bind("<Button-1>",lambda _:self.entry.focus_set())
        filters=tk.Frame(parent,bg=bg)
        filters.pack(fill="x",pady=(0,px(7)))
        self.filters={}
        for title in ("全部","固定与最近","内置","每日配置","任务计划","录制"):
            b=self.button(filters,title,lambda c=title:self.filter(c))
            b.pack(side="left",padx=(0,px(5)))
            self.filters[title]=b
        self.button(filters,"›",lambda:self.step(4)).pack(side="right")
        self.counter=tk.Label(filters,bg=bg,font=(FONT,9),fg=MUTED)
        self.counter.pack(side="right",padx=px(7))
        self.button(filters,"‹",lambda:self.step(-4)).pack(side="right")
        self.listing=tk.Frame(parent,bg=bg,height=px(232))
        self.listing.pack(fill="x")
        self.listing.pack_propagate(False)
        self.empty=tk.Label(self.listing,bg=WHITE,fg=MUTED,font=(FONT,10))
        self.note=tk.Label(parent,bg=bg,fg=MUTED,font=(FONT,9),anchor="w")
        self.note.pack(fill="x",pady=px(4))
        self.footer=tk.Frame(parent,bg="#e9f2fa",height=px(38))
        self.footer.pack_propagate(False)
        self.footer_button=self.button(self.footer,"停止",self.repeat_or_stop)
        self.footer_button.pack(side="right",padx=px(6))
        self.status=tk.Label(self.footer,font=(FONT,10),bg=self.footer["bg"],fg=INK,anchor="w")
        self.status.pack(side="left",fill="x",expand=True,padx=px(10))
        self.query.trace_add("write",lambda *_:self.refresh())
        for key,delta in (("Up",-1),("Down",1),("Prior",-4),("Next",4)):
            self.entry.bind("<"+key+">",lambda _,d=delta:self.step(d))
        self.entry.bind("<Escape>",lambda _:self.clear())
        self.entry.bind("<Return>",lambda _:self.selected())

    def button(self,parent,title,command):
        return tk.Button(parent,text=title,command=command,relief="flat",bg=WHITE,fg=BLUE,
                         cursor="hand2",font=(FONT,10),bd=0,padx=self.px(10),pady=self.px(4),
                         activebackground="#dbeafa",activeforeground=BLUE)

    def open(self):
        self.items=catalog(self.db)
        if self.last and self.last.key not in self.items and not self.active:
            self.last=None
            self.footer.pack_forget()
        self.refresh()
        self.entry.after_idle(self.entry.focus_set)

    def clear(self):
        self.query.set("")
        self.entry.focus_set()
        return "break"

    def filter(self,title):
        self.category=title
        self.refresh()
        self.entry.focus_set()

    def refresh(self,keep=None):
        self.close_settings()
        self.visible=list(results(self.db,self.items,self.query.get(),self.category))
        self.index=next((i for i,a in enumerate(self.visible) if a.key==keep),0)
        if self.query.get():
            self.hint.place_forget()
        else:
            self.hint.place(x=6,rely=.5,anchor="w")
        for title,b in self.filters.items():
            b.config(bg=BLUE if title==self.category else WHITE,fg=WHITE if title==self.category else BLUE)
        self.draw()

    def pin(self,key):
        pins=self.db.pinned
        if key in pins:
            pins.remove(key)
        else:
            pins.insert(0,key)
            del pins[50:]
        self.save()
        self.refresh()
        self.entry.focus_set()

    def step(self,delta):
        self.choose(self.index+delta)
        return "break"

    def choose(self,index):
        self.close_settings()
        self.index=max(0,min(len(self.visible)-1,index))
        self.draw()
        self.entry.focus_set()

    def draw(self):
        px=self.px
        for w in self.listing.winfo_children():
            if w!=self.empty:
                w.destroy()
        n=len(self.visible)
        first=self.index//4*4
        self.counter.config(text=f"{first//4+1 if n else 0} / {(n+3)//4}")
        self.note.config(text=f"{n} 项    ·    ↑ ↓ 选择    Enter 运行    Esc 清空搜索    ☆ 固定到顶部")
        if not n:
            text="还没有固定或运行过的项目" if self.category=="固定与最近" else "没有匹配项，请换个关键词或分类"
            if self.category=="录制":
                text="未找到匹配的本地录制，可在「自定义录制」中添加"
            self.empty.config(text=text)
            self.empty.place(x=0,y=0,relwidth=1,relheight=1)
            return
        self.empty.place_forget()
        for index,item in enumerate(self.visible[first:first+4],first):
            selected=index==self.index
            bg="#eaf3fc" if selected else WHITE
            row=tk.Frame(self.listing,bg=bg,height=px(54),highlightthickness=1,
                         highlightbackground="#b7d7f4" if selected else "#e6e6e6")
            row.pack(fill="x",pady=(0,px(4)))
            row.pack_propagate(False)
            pinned=item.key in self.db.pinned
            pin=self.button(row,"★" if pinned else "☆",lambda k=item.key:self.pin(k))
            pin.config(bg=bg,fg="#a35e00" if pinned else MUTED,font=("Segoe UI Symbol",15))
            pin.pack(side="left")
            go=self.button(row,item.button,lambda k=item.key:self.run(k))
            go.configure(bg=BLUE if selected else "#f1f5fb",fg=WHITE if selected else BLUE,
                         state="disabled" if self.busy() else "normal")
            go.pack(side="right",padx=px(10))
            if item.key in ("activity","travel"):
                gear=self.button(row,"设置",lambda k=item.key:self.settings(k))
                gear.configure(bg=bg)
                gear.pack(side="right")
            info=tk.Frame(row,bg=bg,cursor="hand2")
            info.pack(side="left",fill="x",expand=True)
            header=tk.Frame(info,bg=bg)
            header.pack(fill="x")
            title=tk.Label(header,text=item.title,font=(FONT,10,"bold"),bg=bg,fg=INK)
            title.pack(side="left")
            kind=tk.Label(header,text=item.category+("  ·  最近" if item.key in self.db.recent else ""),
                          font=(FONT,9),bg=bg,fg=BLUE)
            kind.pack(side="left",padx=px(9))
            desc=tk.Label(info,text=item.detail,font=(FONT,9),bg=bg,fg=MUTED,anchor="w")
            desc.pack(fill="x")
            for w in (info,header,title,kind,desc,row):
                w.bind("<Button-1>",lambda _,i=index:self.choose(i))
                w.bind("<MouseWheel>",lambda event:self.step(-1 if event.delta>0 else 1))

    def close_settings(self):
        if self.drawer:
            self.drawer.destroy()
            self.drawer=None

    def settings(self,key):
        self.close_settings()
        px=self.px
        panel=tk.Frame(self.parent,bg=WHITE,padx=px(16),pady=px(12),
                       highlightthickness=1,highlightbackground="#cad7e3")
        self.drawer=panel
        panel.place(relx=1,y=0,anchor="ne",width=px(336),relheight=1)
        head=tk.Frame(panel,bg=WHITE)
        head.pack(fill="x")
        self.button(head,"关闭",self.close_settings).pack(side="right")
        tk.Label(head,text=self.items[key].title,bg=WHITE,fg=INK,font=(FONT,12,"bold")).pack(side="left")
        rules=self.db.quick_rules.get(key,Rules())
        fields={}
        for attr,title in (("reserve","最低预留像素（0–320）"),("timeout","页面等待秒数（5–90）")):
            if key!="travel" and attr=="reserve":
                continue
            line=tk.Frame(panel,bg=WHITE)
            line.pack(fill="x",pady=px(9))
            tk.Label(line,text=title,bg=WHITE,font=(FONT,10)).pack(side="left")
            old=getattr(rules,attr)
            fields[attr]=tk.StringVar(value="" if old is None else str(old))
            entry=ttk.Entry(line,textvariable=fields[attr],width=7,font=(FONT,10))
            entry.pack(side="right")
            entry.bind("<Escape>",lambda _:self.close_settings())
        entry.focus_set()
        hint=("留空沿用当前每日配置。预留像素取两者中较高的值。仅传送，不进入副本。" if key=="travel"
              else "留空默认等待 14 秒。仅检查活跃度，不自动领取。")
        tk.Label(panel,text=hint,bg=WHITE,fg=MUTED,wraplength=px(288),justify="left",
                 font=(FONT,9)).pack(anchor="w",pady=px(8))
        def apply(start=False):
            raw={k:v.get().strip() for k,v in fields.items() if v.get().strip()}
            try:
                if any(not v.isdecimal() or len(v)>3 for v in raw.values()):
                    raise ValueError("请填写整数或留空。")
                override=Rules(**{k:int(v) for k,v in raw.items()})
            except ValueError as exc:
                messagebox.showwarning("单项设置",str(exc),parent=self.parent)
                return
            self.db.quick_rules[key]=override
            if self.save() is False:
                return
            self.items=catalog(self.db)
            self.refresh(key)
            if start:
                self.run(key)
        bar=tk.Frame(panel,bg=WHITE)
        bar.pack(side="bottom",fill="x")
        def reset():
            for value in fields.values():
                value.set("")
        self.button(bar,"恢复默认",reset).pack(side="left")
        self.button(bar,"保存并运行",lambda:apply(True)).pack(side="right")
        self.button(bar,"保存",apply).pack(side="right")

    def selected(self):
        if self.visible:
            self.run(self.visible[self.index].key,keyboard=True)
        return "break"

    def run(self,key,keyboard=False):
        if self.drawer or self.busy() or self.parent.grab_current():
            return
        self.items=catalog(self.db)
        item=self.items.get(key)
        if not item:
            self.refresh()
            self.note.config(text="原任务已经移除或改名，请重新选择。")
            return
        try:
            preview,groups,plan,confirm=resolve(self.db,key)
        except Exception as exc:
            messagebox.showinfo("无法运行",str(exc),parent=self.parent)
            return
        if confirm or (keyboard and not preview):
            if not messagebox.askokcancel("快速运行 · "+item.title,(confirm or item.detail)+"\n\n确认执行？F8 可停止。",parent=self.parent):
                return
        result=self.launch(preview,(groups,"preview" if preview else "auto") if groups else None,
                           plan,label_text="快速运行 · "+item.title,
                           profile=item.title if key.startswith("profile:") else None)
        if result not in ("已启动预览","已启动执行"):
            self.note.config(text="未启动，请检查运行日志。")
            return
        self.active=item
        self.last=item
        self.db.recent=list(dict.fromkeys([key,*self.db.recent]))[:12]
        self.save()
        self.status.config(text=item.title+"   ·   "+result)
        self.footer_button.config(text="停止")
        self.footer.pack(fill="x")
        self.refresh(key)

    def repeat_or_stop(self):
        if self.active:
            self.stop()
        elif self.last:
            self.run(self.last.key,keyboard=True)

    def finish(self,outcome,seconds):
        if self.active:
            self.status.config(text=f"{self.active.title}   ·   {outcome}   ·   {seconds:.1f} 秒")
            self.footer_button.config(text="重新运行")
            self.active=None
        if self.parent.winfo_ismapped():
            self.draw()
