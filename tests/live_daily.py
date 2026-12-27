"""Opt-in daily run, single or budgeted normal payouts. No scheduled tasks or profile writes."""
from datetime import datetime
from dataclasses import replace
from pathlib import Path
from queue import Queue, Empty
from threading import Thread, Event
from time import monotonic
import sys
import tkinter as tk
import cv2 as cv
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from runtime import Stopped,activate_game,bind,mss,api,key
from builtin import Guide,run_route,SIZE,after_payment
from plans import Plan,ZHENHONG
from combat import ZHENHONG_WALK
from income import city_sign,shop_screen
from launch import needs_admin
from overlay import LogOverlay
from settlement import RunReceipt
sys.path.insert(0,str(ROOT/"tests"))
from daily_report import render

PLAN=Plan(rotation=ZHENHONG,income=True,mission_points=True,claim_activity=True,approach=True,
          combat=True,souvenir=True,payout="普通 40",rounds=1,leave=True,
          defer_activity=True,timeout=30,stage_waits=(30,50,50,35))
BASE=ROOT/"build"/"daily-live"


class Recorder:
    def __init__(self,folder):
        self.folder=folder
        self.frame=None
        self.count=0
        self.last=0

    def save(self,force=False):
        if self.frame is None or self.count>=300 or (not force and monotonic()-self.last<2):
            return
        self.count+=1
        self.last=monotonic()
        image=cv.resize(self.frame[:,:,:3],SIZE,interpolation=cv.INTER_AREA)
        image[-54:,:340]=0
        ok,data=cv.imencode(".jpg",image,[cv.IMWRITE_JPEG_QUALITY,89])
        if not ok:
            raise Stopped("截图编码失败")
        (self.folder/f"{self.count:03d}.jpg").write_bytes(data.tobytes())


def execute(stop,handle,log,rec,marker,receipt,dungeon_only=False,exit_only=False,chain=False):
    if chain and (not dungeon_only or exit_only):
        raise Stopped("连战仅可从门口开始")
    if needs_admin():
        raise Stopped("请右键以管理员身份运行本次测试")
    if marker.exists() and not exit_only and not chain:
        raise Stopped("本次测试已尝试过 40 点领取，禁止再次运行")
    window=bind(stop,log,handle)
    x,y,w,h=window.rect
    deadline=monotonic()+600
    with mss() as camera:
        def capture():
            stop.wait(.22)
            window.guard()
            if monotonic()>deadline:
                raise Stopped("达到十分钟测试上限")
            frame=np.asarray(camera.grab((x,y,x+w,y+h)))
            window.guard()
            rec.frame=frame
            rec.save()
            return frame
        guide=Guide()
        if exit_only:
            if not marker.exists():
                raise Stopped("无本次领取记录")
            def leave(point):
                x,y=point
                if not (600<x<950 and 930<=y<=1050 or 1068<x<1448 and 644<y<864):
                    raise Stopped("不是退出或确认区域")
                rec.save(True)
                log(f"截图 {rec.count:03d} · 仅退出 {point}")
                window.act(point,SIZE)
            return after_payment(guide,capture,leave,log,monotonic,PLAN,None,1,(40,),receipt)
        start=None
        plan=PLAN
        for _ in range(2):
            page=guide.detect(capture())[0]
            if start is not None and page!=start:
                raise Stopped("启动页面尚未稳定")
            start=page
            if dungeon_only:
                if page not in ("魔术舞台交互","魔术舞台传送落点"):
                    raise Stopped("请在副本外正对胡迪尼的魔术舞台，看到红幕或 F 提示后再开始")
                plan=replace(PLAN,income=False,activity=False,travel=False,defer_activity=False,rounds=9 if chain else 1)
                continue
            if page in ("每日活跃度","活跃奖励候选","活跃奖励已领完"):
                plan=replace(PLAN,income=False)
                continue
            if page not in ("游戏主界面","魔术舞台交互","魔术舞台传送落点") and not (
                    page=="未知" and (city_sign(guide.frame,guide.rec) or shop_screen(guide.frame,guide.rec))):
                raise Stopped("请先回到大世界，再运行测试")
        if not plan.income:
            log("从"+start+"继续硬币记，跳过商铺和活跃任务" if dungeon_only else "从活跃度页继续，本轮不重复收取一咖舍收益")
            log(("shop",False))
        last_page=None
        def progress(stage,page):
            nonlocal last_page
            if last_page!=page:
                last_page=page
                log(f"识别 · {page}")

        def act(action):
            window.guard()
            if action not in ("普攻","E","Q","W"):
                rec.save(True)
                log(f"截图 {rec.count:03d} · 准备操作 {action}")
            if isinstance(action,tuple) and guide.detect(rec.frame)[0]=="本性像素领取确认":
                if receipt.attempts>=plan.rounds or guide.payment_target(40)!=action:
                    raise Stopped("仅允许预算内普通 40 点领取")
                if chain:
                    if receipt.attempts!=receipt.panels:
                        raise Stopped("上一局尚未结算")
                    (rec.folder/f"normal-{receipt.attempts+1}.attempted").touch(exist_ok=False)
                else:
                    marker.touch(exist_ok=False)
            window.act(action,SIZE)
            if action in ("W",ZHENHONG_WALK,"A","D","E","Q","普攻"):
                log("已执行 · "+action)
        return run_route(capture,act,log,False,plan=plan,receipt=receipt,progress=progress,shop_overlay=lambda active:log(("shop",active)))


def main():
    chain=sys.argv[1:]==["--chain-normal"]
    dungeon_only=chain or sys.argv[1:]==["--dungeon-only"]
    exit_only=sys.argv[1:]==["--exit-only"]
    if not exit_only and not dungeon_only and sys.argv[1:]!=["--one-normal"]:
        raise SystemExit("请使用 Run-Daily-Test.cmd")
    folder=BASE/datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    folder.mkdir(parents=True)
    root=tk.Tk()
    root.withdraw()
    overlay=LogOverlay(root)
    overlay.settings=replace(overlay.settings,corner="右下")
    overlay.begin(False,"硬币记连战 · 普通 40 · 不补充" if chain else "仅退出结算 · 不再挑战" if exit_only else "每日一条龙 · 1 局上限 40 点")
    events=Queue()
    stop=Event()
    rec=Recorder(folder)
    receipt=RunReceipt()
    def log(msg):
        if isinstance(msg,str):
            with (folder/"run.log").open("a",encoding="utf8") as stream:
                print(datetime.now().strftime("%H:%M:%S"),msg,file=stream)
        events.put(msg)
    def worker():
        outcome="待接管"
        try:
            if chain:
                log("硬币记 VI 连战 · 按进场余额每局普通 40 点，不补充")
            elif exit_only:
                log("仅退出已领取的结算页")
            else:
                log("硬币记 VI · 普通最多 40 点" if dungeon_only else "一咖舍 → 活跃度 → 硬币记 VI → 复查 · 普通最多 40 点")
            api.GetAsyncKeyState(key.VK_F8)
            result=execute(stop,activate_game(),log,rec,BASE/"one-normal.attempted",receipt,dungeon_only,exit_only,chain)
            outcome=result or "流程停止，请核对日志"
        except Exception as exc:
            log(type(exc).__name__+" · "+str(exc))
        finally:
            try:
                rec.save(True)
                if receipt.summary():
                    log(receipt.summary())
                log(f"{outcome} · 截图 {rec.count} 张")
                try:
                    render(BASE)
                except (ValueError,OSError):
                    log("回放索引未更新，截图仍在本地目录")
            finally:
                events.put(None)
    def poll():
        try:
            while True:
                msg=events.get_nowait()
                if msg is None:
                    overlay.finish("已停止 · 请查看日志")
                    root.after(4200,root.destroy)
                    return
                if isinstance(msg,tuple) and msg[0]=="shop":
                    overlay.settings=replace(overlay.settings,corner="右下" if msg[1] else "左下")
                    overlay.show(overlay.game_rect)
                elif isinstance(msg,tuple):
                    overlay.show(msg)
                else:
                    overlay.append(msg)
        except Empty:
            root.after(50,poll)
    root.after(500,Thread(target=worker,daemon=True).start)
    root.after(50,poll)
    root.mainloop()


if __name__=="__main__":
    main()
