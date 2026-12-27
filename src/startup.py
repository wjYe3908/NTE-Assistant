"""Startup panel. Window selection is session-local. Only explicit clicks start a launcher."""
from pathlib import Path
from time import monotonic
import tkinter as tk
from tkinter import filedialog,messagebox
from PIL import Image,ImageTk,ImageOps
from launch import shortcuts,open_launcher,local_file
from runtime import gui,game_windows,choose_game,Stopped

WHITE="#ffffff"
INK="#202020"
BLUE="#0067b8"
MUTED="#616161"


def draw_city(canvas,w,h):
    # The default artwork scales with the panel, without an external image.
    for i in range(90):
        t=i/89
        color="#%02x%02x%02x"%(int(25+62*t),int(49+71*t),int(100+94*t))
        canvas.create_rectangle(w*i/90,0,w*(i+1)/90+1,h,fill=color,outline="")
    cx,cy=w*.78,h*.55
    r=h*.38
    canvas.create_oval(cx-r,cy-r,cx+r,cy+r,fill="#f9d8a8",outline="")
    for i in range(3):
        canvas.create_arc(cx-r*(1.9+i*.55),cy-r*(.7+i*.17),cx+r*(1.9+i*.55),cy+r*(.7+i*.17),
                          start=180+i*14,extent=221,style="arc",outline="#b7d5ed")
    for layer,color in enumerate(("#486cad","#304e8a","#1c335f")):
        for i in range(32):
            x=w*(.4+i*.021)
            y=h*(.54+.125*layer+((i*13+7*layer)%11)*.021)
            if i in (9,11,22,23) and layer==1:
                y-=h*.36
            width=w*.023
            canvas.create_rectangle(x,y,x+width,h,fill=color,outline="")
            if layer==1:
                canvas.create_line(x+width*.42,y,x+width*.42,y-h*.07,fill=color,width=2)
                for j in range(1,7):
                    if (i+j)%3:
                        canvas.create_line(x+3,y+j*7,x+width*.52,y+j*7,fill="#9cbcdc")
    canvas.create_polygon(w*.38,h,w*.66,h*.92,w*.93,h*.72,w,h*.7,w,h,fill="#15294e")
    canvas.create_line(w*.55,h,w,h*.72,fill="#ffcb8c",width=2)


class Startup:
    def __init__(self,parent,prefs,px,save,buttons,button,panel,label,actions):
        self.parent=parent
        self.root=parent.winfo_toplevel()
        self.prefs=prefs
        self.save=save
        self.px=px
        self.deadline=0
        self.detected=shortcuts()
        self.art=None
        self.load_art()
        self.banner=tk.Canvas(parent,height=px(124),highlightthickness=0,bg="#193164")
        self.banner.pack(fill="x",pady=(0,px(9)))
        self.banner.bind("<Configure>",lambda _:self.draw())
        self.banner.bind("<Button-3>",self.customize)
        self.banner.tag_bind("custom","<Button-1>",self.customize)
        self.banner.tag_bind("docs","<Button-1>",self.docs)
        for tag in ("custom","docs"):
            self.banner.tag_bind(tag,"<Enter>",lambda _:self.banner.config(cursor="hand2"))
            self.banner.tag_bind(tag,"<Leave>",lambda _:self.banner.config(cursor=""))
        def card(title,commands):
            frame=panel(parent,WHITE,10,fill="x",pady=px(3))
            line=tk.Frame(frame,bg=WHITE)
            line.pack(fill="x",padx=px(11),pady=px(7))
            for caption,callback,primary in commands:
                btn=button(line,caption,callback,BLUE if primary else WHITE,WHITE if primary else BLUE)
                buttons.append(btn)
            label(line,title,10,INK,True,anchor="w")
            value=label(line,"",9,MUTED,anchor="w",pady=(px(3),0))
            value.config(width=1,anchor="w")
            value.pack_configure(fill="x")
            return value
        self.state=card("异环窗口",[("选择窗口",self.pick_window,False),("测试捕获",actions["capture"],False)])
        self.path=card("游戏启动器",[("启动游戏",self.launch,True),("选择文件",self.pick,False),("自动查找",self.discover,False)])
        self.engine=card("画面识别",[("只读监听",actions["watch"],True),("识别预览",actions["preview"],False)])
        self.engine.config(text="简体中文   ·   16:9   ·   最低 1280 × 720   ·   F8 停止")
        self.update_path()
        self.tip=label(parent,"启动游戏后请手动登录。检测到大世界后，可前往「每日任务」执行。",9,MUTED,anchor="w",pady=px(6))

    def load_art(self):
        if not self.prefs.banner:
            return
        try:
            path=local_file(self.prefs.banner,(".jpg",".jpeg",".png",".webp"))
            with Image.open(path) as img:
                if img.width*img.height>25000000:
                    raise ValueError("图片过大")
                self.art=img.convert("RGB")
                self.art.thumbnail((2560,1440))
        except (OSError,ValueError,Image.DecompressionBombError):
            self.art=None

    def draw(self):
        c=self.banner
        w,h=c.winfo_width(),c.winfo_height()
        if min(w,h)<2:
            return
        c.delete("all")
        if self.art is None:
            draw_city(c,w,h)
        else:
            fitted=ImageOps.fit(self.art,(w,h))
            self.photo=ImageTk.PhotoImage(fitted)
            c.create_image(0,0,image=self.photo,anchor="nw")
            c.create_rectangle(0,0,w,h,fill="#000000",stipple="gray50",outline="")
        for text,size,y,tag in (("异环助手",20,30,"title"),("每日任务与游戏辅助",10,63,"subtitle"),
                                ("查看使用说明   ›",10,97,"docs")):
            c.create_text(self.px(23),self.px(y),text=text,anchor="w",fill=WHITE,
                          font=("Microsoft YaHei UI",size,"bold" if tag=="title" else "normal"),tags=tag)
        c.create_text(w-self.px(16),self.px(18),text="更换背景  ▾",font=("Microsoft YaHei UI",9),
                      anchor="e",fill=WHITE,tags="custom")

    def customize(self,event):
        menu=tk.Menu(self.root,tearoff=False)
        def set_image(reset=False):
            path="" if reset else filedialog.askopenfilename(parent=self.root,title="选择启动页背景",
                        filetypes=[("背景图片","*.png *.jpg *.jpeg *.webp")])
            if not path and not reset:
                return
            old=self.prefs.banner,self.art
            self.prefs.banner=path
            self.art=None
            self.load_art()
            if not reset and self.art is None:
                self.prefs.banner,self.art=old
                messagebox.showwarning("背景图片","无法读取图片，请选择不超过 2500 万像素的本地图片。",parent=self.root)
                return
            self.save()
            self.draw()
        menu.add_command(label="选择本地图片…",command=set_image)
        menu.add_command(label="恢复默认背景",command=lambda:set_image(True))
        try:
            menu.tk_popup(event.x_root,event.y_root)
        finally:
            menu.grab_release()
            menu.destroy()

    def docs(self,event=None):
        path=Path(__file__).parent/"daily.md"
        if not path.exists():
            path=Path(__file__).parents[1]/"docs"/"daily.md"
        try:
            lines=path.read_text("utf8").splitlines()
        except OSError as exc:
            messagebox.showwarning("使用说明",str(exc),parent=self.root)
            return
        dlg=tk.Toplevel(self.root)
        dlg.title("异环助手 · 使用说明")
        dlg.transient(self.root)
        dlg.geometry(f"{self.px(750)}x{self.px(520)}")
        view=tk.Text(dlg,wrap="char",font=("Microsoft YaHei UI",10),bd=0,
                     padx=self.px(24),pady=self.px(16),spacing3=self.px(6))
        scroll=tk.Scrollbar(dlg,command=view.yview)
        scroll.pack(side="right",fill="y")
        view.configure(yscrollcommand=scroll.set)
        view.pack(fill="both",expand=True)
        view.tag_config("title",foreground=BLUE,font=("Microsoft YaHei UI",13,"bold"))
        for line in lines:
            if not line.startswith("!["):
                view.insert("end",line.lstrip("# ").replace("**","").replace("`","")+"\n",
                            "title" if line.startswith("#") else "body")
        view.config(state="disabled")
        dlg.bind("<Escape>",lambda _:dlg.destroy())

    def update_path(self):
        self.path.config(text=Path(self.prefs.launcher).name if self.prefs.launcher else
                         ("自动  ·  "+self.detected[0].name if self.detected else "未发现快捷方式，请选择本地启动器"))

    def pick(self):
        path=filedialog.askopenfilename(parent=self.root,title="选择游戏启动器",filetypes=[("程序或快捷方式","*.exe *.lnk")])
        if path:
            try:
                local_file(path,(".lnk",".exe"))
            except ValueError as exc:
                messagebox.showwarning("选择启动器",str(exc),parent=self.root)
                return
            self.prefs.launcher=path
            self.save()
            self.update_path()

    def discover(self):
        self.detected=shortcuts()
        if not self.detected:
            self.tip.config(text="未找到桌面快捷方式，已保留现有设置。")
            return
        self.prefs.launcher=""
        self.save()
        self.update_path()
        self.tip.config(text="已切换为自动查找桌面快捷方式。")

    def launch(self):
        if game_windows():
            self.tip.config(text="已检测到异环窗口，无需重复启动。")
            return
        if self.deadline>monotonic():
            return
        path=self.prefs.launcher or (str(self.detected[0]) if self.detected else "")
        if not path:
            self.pick()
            return
        if not messagebox.askokcancel("启动游戏","请确认启动入口：\n"+path,parent=self.root):
            return
        try:
            open_launcher(path)
        except (OSError,ValueError) as exc:
            messagebox.showwarning("启动游戏",str(exc),parent=self.root)
            return
        self.deadline=monotonic()+60
        self.tip.config(text="已打开启动入口，等待游戏窗口。请在启动器内操作。")

    def update(self,hwnd=None,error=""):
        if hwnd:
            _,_,w,h=gui.GetClientRect(hwnd)
            valid=h>=720 and abs(w/h-16/9)<=.018
            info="已最小化" if gui.IsIconic(hwnd) else ("窗口尺寸符合要求" if valid else "需调整为 16:9 且至少 720p")
            self.state.config(text=f"{w} × {h}   ·   {info}",fg="#127343" if valid else "#995400")
            if self.deadline:
                self.deadline=0
                self.tip.config(text="已找到异环。请完成登录后使用识别预览。")
        else:
            self.state.config(text=error or "等待游戏窗口",fg=MUTED)
            if self.deadline and monotonic()>=self.deadline:
                self.deadline=0
                self.tip.config(text="60 秒内未找到窗口，请检查启动器。助手仍会继续检测。")

    def pick_window(self):
        menu=tk.Menu(self.root,tearoff=False)
        def choose(hwnd):
            try:
                choose_game(hwnd)
                self.update(hwnd)
                self.tip.config(text="已切换到自动选择。" if not hwnd else f"本次仅使用所选窗口  ·  {hwnd}")
            except (Stopped,gui.error) as exc:
                self.tip.config(text=str(exc))
        menu.add_command(label="自动选择唯一的异环窗口",command=lambda:choose(None))
        for handle in game_windows():
            try:
                _,_,w,h=gui.GetClientRect(handle)
                menu.add_command(label=f"异环   {w} × {h}   ·   {handle}",command=lambda h=handle:choose(h))
            except gui.error:
                continue
        try:
            menu.tk_popup(self.root.winfo_pointerx(),self.root.winfo_pointery())
        finally:
            menu.grab_release()
            menu.destroy()
