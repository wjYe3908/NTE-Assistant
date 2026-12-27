"""Foreground-only recognition and two opt-in interaction prompts."""
from time import monotonic

import numpy as np

from builtin import Guide,SIZE
from runtime import api,bind,mss,check_stop


PROMPTS={"魔术舞台交互":"stage","领取纪念品":"gift"}


def describe(page,value,rules,threshold):
    if page in PROMPTS:
        return "胡迪尼的魔术舞台 · F 交互" if page=="魔术舞台交互" else "魔术帽 · F 打开领取页"
    if rules.activity:
        if page=="活跃奖励候选":
            return "活跃度已满 · 发现奖励候选，请核对"
        if page in ("每日活跃度","活跃奖励已领完","环期每日任务"):
            return page+(" · "+value if value else "")
    if rules.balance:
        if page in ("本性像素不足","本性像素领取确认"):
            return page+(" · "+value if value else "")
        if page in ("硬币记入口","材料分类","异象界域·硬币记 VI","异象界域·合订本") and value:
            amount=int(value.split("/")[0])
            count=max(0,(amount-(threshold-40))//40)
            return f"本性像素 {value} · 扣除预留后可普通领取 {count} 次"
    if rules.battle:
        if page=="挑战成功":
            return page+(" · "+value if value else " · 请寻找魔术帽")
        if page in ("副本起点","副本战斗","异象空间退出确认","魔术舞台传送落点"):
            return page


class Watch:
    def __init__(self,rules,threshold,preview):
        self.rules=rules
        self.threshold=threshold
        self.preview=preview
        self.previous=None
        self.frames=0
        self.reported=None
        self.locks=set()
        self.last_press=float("-inf")
        self.pending=None

    def observe(self,obs,act,log,now):
        page,value=obs
        self.frames=self.frames+1 if obs==self.previous else 1
        self.previous=obs
        if self.pending and now-self.last_press>=6:
            log("未确认交互结果，本次不再重按 F")
            self.pending=None
        if self.frames<3 or page=="未知":
            return
        if self.pending=="stage" and page in ("异象界域·合订本","异象界域·硬币记 VI"):
            log("舞台界面已打开，选关由你操作")
            self.pending=None
        elif self.pending=="gift" and page=="本性像素领取确认":
            log("已打开领取页，领取方式由你确认")
            self.pending=None
        # A new encounter must pass a positive scene boundary. Noise never rearms F.
        if page=="魔术舞台传送落点":
            self.locks.discard("stage")
        if page=="副本起点":
            self.locks.discard("gift")
        note=describe(page,value,self.rules,self.threshold)
        if note and note!=self.reported:
            log(note)
        self.reported=note
        key=PROMPTS.get(page)
        if not key or not getattr(self.rules,key) or key in self.locks or now-self.last_press<3:
            return
        self.locks.add(key)
        if self.preview:
            log("只读预览 · 命中白名单，未按 F")
            return
        self.last_press=now
        self.pending=key
        if act("F") is False:
            self.pending=None
        else:
            log("白名单已确认 · 按 F 一次")


def monitor(rules,threshold,preview,stop,log,handle):
    window=bind(stop,log,handle)
    guide=Guide()
    watch=Watch(rules,threshold,preview)
    x,y,w,h=window.rect
    log(f"实时触发 · 间隔 {rules.interval} 毫秒 · 连续核对三帧")
    def interact(key):
        if api.GetAsyncKeyState(ord("F")) & 0x8000:
            log("检测到手动按 F，已跳过自动交互")
            return False
        window.act(key,SIZE)
        return True
    with mss() as camera:
        while True:
            window.guard()
            frame=np.asarray(camera.grab((x,y,x+w,y+h)))
            window.guard()
            obs=guide.detect(frame)
            window.guard()
            watch.observe(obs,interact,log,monotonic())
            for _ in range(rules.interval//50):
                stop.wait(.05)
                check_stop(stop)
