"""Window background, kept separate from the startup banner and game overlays."""
from dataclasses import replace
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from PIL import Image,ImageTk,ImageOps
from launch import local_file
from plans import Wallpaper,STRETCH

BASE="#f9f9f9"


def read_image(value):
    path=local_file(value,(".png",".jpg",".jpeg",".webp"))
    with Image.open(path) as image:
        if image.width*image.height>25000000:
            raise ValueError("请选择不超过 2500 万像素的图片")
        image=ImageOps.exif_transpose(image)
        if "A" in image.getbands() or "transparency" in image.info:
            backdrop=Image.new("RGB",image.size,BASE)
            backdrop.paste(image,mask=image.convert("RGBA").getchannel("A"))
            return backdrop
        return image.convert("RGB")


def compose(source,size,style):
    canvas=Image.new("RGB",size,BASE)
    if not style.opacity or source is None:
        return canvas
    art=source.rotate(-style.rotation,expand=True) if style.rotation else source
    center=tuple(k/100 for k in style.focus)
    if style.stretch=="等比填充":
        layer=ImageOps.fit(art,size,Image.Resampling.BILINEAR,centering=center)
    elif style.stretch=="填充":
        layer=art.resize(size,Image.Resampling.BILINEAR)
    else:
        if style.stretch=="等比适应":
            factor=min(size[0]/art.width,size[1]/art.height)
            art=art.resize(tuple(max(1,round(d*factor)) for d in art.size),Image.Resampling.BILINEAR)
        layer=canvas.copy()
        layer.paste(art,tuple(round((d-a)*p) for d,a,p in zip(size,art.size,center)))
    return Image.blend(canvas,layer,style.opacity/100)


class Backdrop:
    def __init__(self,root,prefs,save):
        self.root=root
        self.prefs=prefs
        self.save=save
        self.source=self.image=self.job=None
        self.key=None
        self.state=tk.StringVar(root)
        self.layers={}
        self.labels={}
        self.picture=None
        if prefs.wallpaper.path:
            try:
                self.source=read_image(prefs.wallpaper.path)
            except (OSError,ValueError,Image.DecompressionBombError):
                pass
        self.describe()
        root.bind("<Configure>",self.changed,add="+")
        root.bind("<Map>",self.changed,add="+")

    def describe(self):
        style=self.prefs.wallpaper
        if self.source:
            name=Path(style.path).name
            self.state.set(f"{name[:25]}  ·  {style.stretch}  ·  {style.opacity}%")
        else:
            self.state.set("图片不可用，已显示默认背景" if style.path else "选择本地图片，可调整不透明度、填充方式及方向。")

    def changed(self,event):
        if self.source is None or self.job is not None:
            return
        widget=event.widget
        if widget is self.root or (isinstance(widget,(tk.Frame,tk.Label)) and widget.winfo_toplevel() is self.root
                                    and widget.cget("bg")==BASE):
            self.job=self.root.after(60,self.paint)

    def paint(self):
        self.job=None
        size=self.root.winfo_width(),self.root.winfo_height()
        style=self.prefs.wallpaper
        if not self.source or not style.opacity or min(size)<2:
            self.clean()
            return
        if self.key!=(size,style):
            self.picture=compose(self.source,size,style)
            self.image=ImageTk.PhotoImage(self.picture,master=self.root)
            self.key=(size,style)
        # All frames share one image. Clipping inside each parent keeps it aligned
        # across page margins, nested panels and the space between task cards.
        x0,y0=self.root.winfo_rootx(),self.root.winfo_rooty()
        def visit(parent):
            for widget in parent.winfo_children():
                if isinstance(widget,tk.Label) and widget.cget("bg")==BASE and widget.winfo_ismapped():
                    self.paint_label(widget,x0,y0)
                    continue
                if not isinstance(widget,tk.Frame) or not widget.winfo_ismapped():
                    continue
                if widget.cget("bg")!=BASE:
                    continue
                layer=self.layers.get(widget)
                if layer is None or not layer.winfo_exists():
                    layer=tk.Label(widget,bd=0,highlightthickness=0,padx=0,pady=0,takefocus=0)
                    self.layers[widget]=layer
                    layer.lower()
                layer.configure(image=self.image)
                layer.place(x=x0-widget.winfo_rootx(),y=y0-widget.winfo_rooty(),
                            width=size[0],height=size[1],bordermode="outside")
                visit(widget)
        visit(self.root)
        for frame in list(self.layers):
            if not frame.winfo_exists() or not frame.winfo_ismapped():
                self.layers.pop(frame).destroy()
        for widget in list(self.labels):
            if not widget.winfo_exists() or not widget.winfo_ismapped():
                self.restore(widget)

    def restore(self,widget):
        _,_,pad,fg=self.labels.pop(widget)
        if widget.winfo_exists():
            widget.configure(image="",compound="none",padx=pad[0],pady=pad[1],fg=fg)

    def paint_label(self,widget,x0,y0):
        if widget.cget("image") and widget not in self.labels:
            return
        if int(widget.cget("width")) or int(widget.cget("height")):
            return
        x,y=widget.winfo_rootx()-x0,widget.winfo_rooty()-y0
        w,h=widget.winfo_width(),widget.winfo_height()
        key=(self.key,x,y,w,h,widget.cget("text"))
        old=self.labels.get(widget)
        if old and old[0]==key:
            return
        if old and old[0][-1]!=key[-1]:
            self.restore(widget)
            return
        if w<1 or h<1 or w>widget.winfo_reqwidth() or h>widget.winfo_reqheight():
            return
        pad=old[2] if old else (widget.cget("padx"),widget.cget("pady"))
        fg=old[3] if old else widget.cget("fg")
        part=self.picture.crop((x,y,x+w,y+h))
        luminance=part.convert("L").resize((1,1),Image.Resampling.BOX).getpixel((0,0))
        color="#ffffff" if luminance<120 else "#202020" if luminance<195 else fg
        photo=ImageTk.PhotoImage(part,master=self.root)
        widget.configure(image=photo,compound="center",padx=0,pady=0,fg=color)
        self.labels[widget]=key,photo,pad,fg

    def clean(self):
        for layer in self.layers.values():
            if layer.winfo_exists():
                layer.destroy()
        self.layers.clear()
        for widget in list(self.labels):
            self.restore(widget)
        self.key=self.image=self.picture=None

    def commit(self,style,source):
        old=self.prefs.wallpaper
        self.prefs.wallpaper=style
        if self.save() is False:
            self.prefs.wallpaper=old
            return False
        if self.job is not None:
            self.root.after_cancel(self.job)
        self.source=source
        self.key=None
        self.paint()
        self.describe()
        return True

    def edit(self,px,button):
        dialog=tk.Toplevel(self.root)
        dialog.title("主窗口自定义背景")
        dialog.transient(self.root)
        dialog.resizable(False,False)
        dialog.config(bg=BASE,padx=px(16),pady=px(14))
        style=self.prefs.wallpaper
        art=self.source
        w=px(540)
        h=min(px(325),round(w*self.root.winfo_height()/self.root.winfo_width()))
        canvas=tk.Canvas(dialog,width=w,height=h,highlightthickness=0,bg="#e9eef5")
        canvas.pack()
        mode=tk.StringVar(dialog,value=style.stretch)
        level=tk.IntVar(dialog,value=style.opacity)
        def redraw(*_):
            nonlocal style
            style=replace(style,stretch=mode.get(),opacity=level.get())
            canvas.delete("all")
            if art is None:
                canvas.create_text(w//2,h//2,text="选择图片后预览主窗口背景",fill="#606060",font=("Microsoft YaHei UI",11))
                return
            if style.stretch=="原始尺寸":
                shot=compose(art,(self.root.winfo_width(),self.root.winfo_height()),style).resize((w,h))
            else:
                shot=compose(art,(w,h),style)
            canvas.photo=ImageTk.PhotoImage(shot,master=dialog)
            canvas.create_image(0,0,image=canvas.photo,anchor="nw")
        def choose():
            nonlocal art,style
            path=filedialog.askopenfilename(parent=dialog,title="选择背景图片",filetypes=[("图片","*.jpg *.jpeg *.png *.webp")])
            if not path:
                return
            try:
                source=read_image(path)
                style=replace(style,path=path,rotation=0,focus=(50,50))
            except (ValueError,OSError,Image.DecompressionBombError) as exc:
                messagebox.showwarning("无法加载背景",str(exc),parent=dialog)
                return
            art=source
            redraw()
        def rotate():
            nonlocal style
            style=replace(style,rotation=(style.rotation+90)%360,focus=(50,50))
            redraw()
        def move(event):
            nonlocal style
            if art and style.stretch!="填充":
                focus=tuple(max(0,min(100,round(100*p/d))) for p,d in ((event.x,w),(event.y,h)))
                style=replace(style,focus=focus)
                redraw()
        def apply():
            if art is not None and self.commit(style,art):
                dialog.destroy()
        canvas.bind("<Button-1>",move)
        canvas.bind("<B1-Motion>",move)
        tk.Label(dialog,text="在预览区点击选择取景位置。填充模式会拉伸整张图片。",bg=BASE,fg="#606060").pack(anchor="w",pady=px(6))
        row=tk.Frame(dialog,bg=BASE)
        row.pack(fill="x")
        ttk.Combobox(row,textvariable=mode,values=STRETCH,state="readonly",width=12).pack(side="left")
        tk.Label(row,text="不透明度（%）",bg=BASE).pack(side="left",padx=px(10))
        tk.Scale(row,from_=0,to=100,variable=level,orient="horizontal",bg=BASE,highlightthickness=0,
                 command=redraw).pack(side="left",fill="x",expand=True)
        mode.trace_add("write",redraw)
        bar=tk.Frame(dialog,bg=BASE)
        bar.pack(fill="x",pady=(px(12),0))
        button(bar,"选择图片",choose,"white","#0067b8","left")
        button(bar,"旋转 90°",rotate,"white","#0067b8","left")
        button(bar,"应用背景",apply,"#0067b8","white")
        button(bar,"取消",dialog.destroy,"white","#202020")
        redraw()
        dialog.update_idletasks()
        dialog.geometry(f"+{max(0,self.root.winfo_rootx()+(self.root.winfo_width()-dialog.winfo_width())//2)}+{max(0,self.root.winfo_rooty()+(self.root.winfo_height()-dialog.winfo_height())//2)}")
        dialog.grab_set()

    def controls(self,parent,px,button,label,panel):
        card=panel(parent,"#ffffff",10,fill="x",pady=4)
        button(card,"设置背景",lambda:self.edit(px,button),"#ffffff","#0067b8")
        button(card,"清除",lambda:self.commit(Wallpaper(),None),"#ffffff","#0067b8")
        label(card,"主窗口自定义背景",10,anchor="w",padx=px(10))
        detail=label(card,"",9,"#606060",anchor="w",padx=px(10),pady=(px(3),0))
        detail.config(textvariable=self.state)
