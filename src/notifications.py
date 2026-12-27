"""Task results delivered on the Tk thread through Windows Shell."""
from collections import deque
from dataclasses import dataclass
from datetime import datetime
import tkinter as tk
import win32con as con
import win32gui as gui

from plans import EVENTS, Notifications


@dataclass(frozen=True)
class Notice:
    event: str
    text: str
    detail: str=""

    def payload(self,settings):
        title="异环助手 · "+EVENTS.get(self.event,"测试通知")
        message=self.text
        if settings.summary and self.detail:
            message+="\n"+self.detail
        # The Shell buffer holds 256 UTF-16 code units including the terminator.
        body=message.encode("utf-16-le",errors="replace")[:510].decode("utf-16-le",errors="ignore")
        level={"异常":gui.NIIF_ERROR,"待接管":gui.NIIF_WARNING,
               "超时":gui.NIIF_WARNING}.get(self.event,gui.NIIF_INFO)
        return title,body,level if settings.sound else level|gui.NIIF_NOSOUND


def result_notice(name,result):
    text=f"{name} · {result['seconds']:.1f} 秒"
    pages=result.get("observations",())
    if pages:
        text+="\n最后识别 · "+pages[-1]
    if result["outcome"]=="待接管":
        help_text={"挑战成功":"请靠近魔术帽，核对奖励。","领取纪念品":"请核对 F 提示或领取界面。",
                   "本性像素领取确认":"请手动选择领取方式。","魔术舞台传送落点":"请沿红毯靠近舞台。",
                   "活跃奖励候选":"请检查活跃奖励和弹窗。","每日活跃度":"请检查尚未完成的活跃任务。"}
        if pages and pages[-1].startswith("已点击领取"):
            text+="\n请核对到账并手动退出，不要重复领取。"
        else:
            text+="\n"+help_text.get(pages[-1] if pages else None,"请核对当前画面和运行日志。")
    extra=[result["receipt"]] if result.get("receipt") else []
    if len(pages)>1:
        extra.append("途经 · "+" → ".join(pages[:-1]))
    if result.get("balance"):
        extra.append("识别时本性像素 · "+result["balance"])
    return Notice(result["outcome"],text,"\n".join(extra))


def scheduled_notice(name,result):
    state=result.removeprefix("补跑 · ")
    if state.startswith("跳过"):
        return Notice("定时跳过",name+" · "+state)
    if state.startswith("启动失败"):
        return Notice("异常",name+" · 定时启动失败，请查看运行日志")


class WindowsChannel:
    def __init__(self,root,icon):
        self.root=root
        self.icon=icon
        self.registered=None
        self.tray=None
        self.timer=None
        root.bind("<Destroy>",self.destroy,add="+")

    def destroy(self,event):
        if event.widget is self.root:
            self.close()

    def register(self):
        hwnd=gui.GetParent(self.root.winfo_id())
        handle=gui.LoadImage(0,str(self.icon),con.IMAGE_ICON,16,16,con.LR_LOADFROMFILE)
        try:
            gui.Shell_NotifyIcon(gui.NIM_ADD,(hwnd,15,gui.NIF_ICON|gui.NIF_TIP,0,handle,"异环助手"))
            self.registered=(hwnd,15)
        finally:
            gui.DestroyIcon(handle)

    def close(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer=None
        if self.registered:
            try:
                gui.Shell_NotifyIcon(gui.NIM_DELETE,self.registered)
            except gui.error:
                pass
            self.registered=None

    def send(self,notice,settings):
        title,body,level=notice.payload(settings)
        if not self.registered and not self.tray:
            self.register()
        try:
            gui.Shell_NotifyIcon(gui.NIM_MODIFY,(*(self.tray or self.registered),gui.NIF_INFO,0,0,
                                 "异环助手",body,10000,title,level))
        except Exception:
            self.close()
            raise
        if self.tray:
            return
        if self.timer is not None:
            self.root.after_cancel(self.timer)
        self.timer=self.root.after(18000,self.close)


class NotificationCenter:
    def __init__(self,root,prefs,icon,busy,log):
        self.prefs=prefs
        self.busy=busy
        self.channel=WindowsChannel(root,icon)
        self.log=log
        self.pending=deque(maxlen=20)
        self.status=tk.StringVar(root,value="尚未发送 · 显示方式受 Windows 通知设置和勿扰模式影响")

    def submit(self,notice):
        if notice and self.prefs.notifications.accepts(notice.event):
            self.pending.append(notice)

    def flush(self):
        if not self.pending or self.busy():
            return
        items=[item for item in self.pending if self.prefs.notifications.accepts(item.event)]
        self.pending.clear()
        if items:
            # Keep the actual run outcome ahead of coincident timer conflicts.
            item=next((n for n in reversed(items) if n.event!="定时跳过"),items[-1])
            if len(items)>1:
                item=Notice(item.event,item.text+f"\n另有 {len(items)-1} 条通知，请查看运行日志",item.detail)
            self.send(item)

    def send(self,item):
        if self.busy():
            self.status.set("任务运行中，请在停止后测试通知。")
            return
        stamp=datetime.now().strftime("%H:%M:%S")
        try:
            self.channel.send(item,self.prefs.notifications)
            self.status.set(stamp+" · 已提交给 Windows · "+EVENTS.get(item.event,"测试通知"))
        except (OSError,gui.error,tk.TclError,ValueError,TypeError) as exc:
            self.status.set(stamp+" · 通知提交失败，请检查 Windows 通知设置")
            self.log("Windows 通知失败 · "+str(exc))


def notification_page(parent,prefs,center,px,save,preference,button,panel,label):
    blue,white,muted="#0067b8","#ffffff","#606060"
    switches={key:tk.BooleanVar(value=getattr(prefs.notifications,key)) for key in ("enabled","summary","sound")}
    checks={key:tk.BooleanVar(value=key in prefs.notifications.events) for key in EVENTS}
    def persist(*_):
        prefs.notifications=Notifications(**{k:v.get() for k,v in switches.items()},
                                         events=tuple(k for k,v in checks.items() if v.get()))
        if not prefs.notifications.enabled:
            center.pending.clear()
            center.channel.close()
        save()
    def select(value):
        for var in checks.values():
            var.set(value)
        persist()
    def test():
        center.send(Notice("测试","这是本机测试通知，没有启动游戏。","示例摘要 · 探索指南 → 每日活跃度"))
    preference(parent,"启用 Windows 通知","仅在任务停止后提醒。关闭时仍可发送测试通知。",switches["enabled"])
    preference(parent,"一条龙结束时附带摘要","显示识别到的阶段和本性像素读数，不代表奖励到账。",switches["summary"])
    preference(parent,"允许提示音","使用 Windows 通知声音，遵循系统音量设置。",switches["sound"])
    for var in switches.values():
        var.trace_add("write",persist)
    card=panel(parent,white,10,fill="x",pady=4)
    header=tk.Frame(card,bg=white)
    header.pack(fill="x",padx=px(10),pady=px(4))
    button(header,"取消选择",lambda:select(False),white,blue)
    button(header,"全选",lambda:select(True),white,blue)
    label(header,"需要通知的事件",10,anchor="w")
    label(header,"未选择事件时接收全部通知。只想静音时请关闭顶部开关。",9,muted,anchor="w")
    grid=tk.Frame(card,bg=white)
    grid.pack(fill="x",padx=px(8),pady=(0,px(6)))
    for i,(key,name) in enumerate(EVENTS.items()):
        grid.columnconfigure(i%4,weight=1,uniform="events")
        tk.Checkbutton(grid,text=name,variable=checks[key],command=persist,bg=white,
                       activebackground=white,font=("Microsoft YaHei UI",10),cursor="hand2").grid(
                           column=i%4,row=i//4,sticky="w")
    line=panel(parent,white,10,fill="x",pady=4)
    button(line,"发送测试通知",test,blue,white)
    label(line,"测试 Windows 通知",10,anchor="w",padx=px(10))
    status=label(line,"",9,muted,anchor="w",padx=px(10),pady=(px(3),0))
    status.config(textvariable=center.status)
