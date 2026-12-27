"""One-shot local diagnostic capture and history viewer for built-in tasks."""
from datetime import datetime
from time import monotonic
import re
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk
import cv2 as cv


class RunImages:
    def __init__(self,base,log):
        self.folder=base/"screenshots"/datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        self.count=0
        self.last=None
        self.log=log
        self.disabled=False

    def capture(self,frame,force=False):
        now=monotonic()
        if self.disabled or self.count>=180 or (not force and self.last is not None and now-self.last<2):
            return
        try:
            if not self.count:
                self.folder.mkdir(parents=True)
            image=cv.resize(frame[:,:,:3],(1600,900),interpolation=cv.INTER_AREA)
            image[-45:,:280]=0
            ok,data=cv.imencode(".jpg",image,[cv.IMWRITE_JPEG_QUALITY,88])
            if not ok:
                raise OSError("JPEG")
            elapsed=int((now-getattr(self,"start",now))*1000)
            path=self.folder/f"{self.count+1:03d}-{elapsed:09d}.jpg"
            path.write_bytes(data.tobytes())
            if self.count==0:
                self.start=now
            self.last=now
            self.count+=1
        except (cv.error,OSError):
            self.disabled=True
            self.log("本次截图保存失败，已关闭截图，任务继续")


def files(base,key):
    if not isinstance(key,str) or not re.fullmatch(r"[0-9]{8}-[0-9]{6}-[0-9]{6}",key):
        return []
    folder=base/"screenshots"/key
    try:
        if folder.resolve().parent!=base.resolve()/"screenshots":
            return []
        return sorted(p for p in folder.iterdir() if re.fullmatch(r"[0-9]{3}-[0-9]{9}\.jpg",p.name)
                      and p.is_file() and not p.is_symlink())[:180]
    except OSError:
        return []


def gallery(parent,paths):
    win=tk.Toplevel(parent,bg="#17191d")
    win.title("运行截图")
    win.transient(parent)
    w=min(1100,int(win.winfo_screenwidth()*.8),int(win.winfo_screenheight()*1.28))
    canvas=tk.Label(win,bg="#17191d",fg="white",bd=0)
    canvas.pack(fill="both",expand=True)
    bar=ttk.Frame(win,padding=10)
    bar.pack(fill="x")
    index=0
    def show(n):
        nonlocal index
        index=max(0,min(len(paths)-1,int(float(n))))
        path=paths[index]
        try:
            with Image.open(path) as img:
                if img.size!=(1600,900):
                    raise ValueError
                canvas.photo=ImageTk.PhotoImage(img.resize((w,w*9//16)),master=win)
                canvas.config(image=canvas.photo,text="")
        except (ValueError,OSError,Image.DecompressionBombError):
            canvas.config(image="",text="截图无法读取")
        status.config(text=f"{index+1} / {len(paths)}    +{int(path.stem[4:])/1000:.1f} 秒")
        pos.set(index)
    ttk.Button(bar,text="上一张",command=lambda:show(index-1)).pack(side="left")
    ttk.Button(bar,text="下一张",command=lambda:show(index+1)).pack(side="right")
    status=ttk.Label(bar,width=24,anchor="center")
    status.pack(side="right")
    pos=tk.IntVar(win)
    ttk.Scale(bar,from_=0,to=len(paths)-1,variable=pos,command=show).pack(side="left",fill="x",expand=True,padx=12)
    win.bind("<Left>",lambda _:show(index-1))
    win.bind("<Right>",lambda _:show(index+1))
    win.bind("<Escape>",lambda _:win.destroy())
    show(0)
    return win
