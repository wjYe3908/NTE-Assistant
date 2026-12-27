"""以用户标记的局部画面为条件，依次执行每日任务。"""
import base64
import json
import os
from pathlib import Path
from time import monotonic

import cv2
import numpy as np

GROUPS = {"entry":"进入游戏", "activity":"每日活跃度", "reward":"领取奖励", "pixels":"硬币记 · 本性像素"}
ROOT = Path(os.getenv("LOCALAPPDATA", Path.home()))/"CoffeeAssistant"/"flows"
SIZE = (1280,720)


def mark(frame, point, end=False):
    x,y = point
    if not (0 <= x < SIZE[0] and 0 <= y < SIZE[1]):
        raise ValueError("鼠标需在游戏内")
    left,top = min(max(0,x-62),1156),min(max(0,y-24),672)
    tile = frame[top:top+48,left:left+124]
    if tile.std()<14:
        raise ValueError("请指向带文字或图案的区域")
    data = cv2.imencode(".png",tile)[1]
    return dict(x=x,y=y,left=left,top=top,end=end,image=base64.b64encode(data).decode())


def unpack(step):
    tile = cv2.imdecode(np.frombuffer(base64.b64decode(step['image']),np.uint8),0)
    if tile is None or tile.shape!=(48,124) or tile.std()<14:
        raise ValueError("步骤模板无效，请重录")
    return tile


def locate(frame,step,tile):
    x,y = step['left'],step['top']
    roi = frame[max(0,y-8):y+56,max(0,x-8):x+132]
    _,score,_,(dx,dy) = cv2.minMaxLoc(cv2.matchTemplate(roi,tile,cv2.TM_CCOEFF_NORMED))
    if score < .90:
        return None
    return (step['x']+dx-min(8,x),step['y']+dy-min(8,y))


def save(group,steps):
    if len(steps)<2 or not steps[-1]['end']:
        raise ValueError("至少标记一次点击，并标记结束画面")
    ROOT.mkdir(parents=True,exist_ok=True)
    path = ROOT/(group+".json")
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(steps),encoding="utf8")
    temp.replace(path)


def load(group):
    path=ROOT/(group+".json")
    if not path.exists():
        raise ValueError(GROUPS[group]+"尚未录制")
    steps=json.loads(path.read_text(encoding="utf8"))
    if not 2<=len(steps)<=101:
        raise ValueError("步骤数无效")
    for i,s in enumerate(steps):
        if not (0<=s['left']<=1156 and 0<=s['top']<=672 and
                s['left']<=s['x']<s['left']+124 and s['top']<=s['y']<s['top']+48
                and s['end'] is (i==len(steps)-1)):
            raise ValueError("步骤坐标或顺序无效")
    result=[]
    for s in steps:
        if group=="pixels" and not s["end"]:
            if not s.get("anchor"):
                raise ValueError("硬币记缺少副本标记，请重新录制")
            s["anchor_tile"]=unpack(s["anchor"])
        result.append((s,unpack(s)))
    return result


def play(plans,capture,click,log,preview=False,clock=monotonic,*,cooldowns=None,identities=None):
    completed=0
    for group,steps in plans:
        key="record:"+group
        if cooldowns and not preview and cooldowns.cooling(key,log):
            continue
        log("开始 · "+GROUPS[group])
        for i,(step,tile) in enumerate(steps,1):
            start=clock()
            last=None
            while True:
                frame=capture()
                if clock()-start>90:
                    raise ValueError(f"{GROUPS[group]} 第 {i} 步等待超时，已停止")
                point=locate(frame,step,tile)
                if group=="pixels" and not step["end"] and not locate(frame,step["anchor"],step["anchor_tile"]):
                    point=None
                if point and point==last:
                    break
                last=point
            if step["end"]:
                log("已确认结束画面 · "+GROUPS[group])
                completed+=1
                if cooldowns and not preview:
                    cooldowns.complete(key,log,(identities or {}).get(group))
                continue
            if preview:
                log(f"预览 {i}/{len(steps)-1} · 请手动点击 {point}")
            else:
                log(f"点击 {i}/{len(steps)-1}")
                click(point)
            # 上一步目标消失后才可继续，不重复点击停留的按钮。
            start=clock()
            missing=0
            while missing<2:
                if clock()-start>30:
                    raise ValueError(f"第 {i} 步画面未切换，已停止")
                missing=missing+1 if locate(capture(),step,tile) is None else 0
    log("每日流程结束")
    return "已结束" if completed else "已跳过"


def run_daily(groups,mode,stop,log,handle,keymap=None,*,cooldowns=None):
    from runtime import bind,api,key,mss
    from cooldowns import signature
    identities={g:signature("record:"+g) for g in groups} if cooldowns and mode=="auto" else {}
    plans=[] if mode=="record" else [(g,load(g)) for g in groups]
    window=bind(stop,log,handle)
    x,y,w,h=window.rect
    with mss() as camera:
        def capture():
            stop.wait(.17)
            window.guard()
            raw=np.asarray(camera.grab((x,y,x+w,y+h)))
            window.guard()
            return cv2.cvtColor(cv2.resize(raw,SIZE,interpolation=cv2.INTER_AREA),cv2.COLOR_BGRA2GRAY)
        if mode!="record":
            return play(plans,capture,lambda p:window.act(p,SIZE),log,mode=="preview",cooldowns=cooldowns,identities=identities)
        from hotkeys import FUNCTIONS,validated
        keys=keymap or validated({})
        anchor_key,mark_key,end_key=(keys[k][1] for k in ("anchor","mark","end"))
        log(f"指向按钮按 {mark_key}，再手动点击。{end_key} 标记结束")
        steps=[]
        anchor=None
        pixels=groups[0]=="pixels"
        if pixels:
            log(f"每步先指向硬币记标题按 {anchor_key}，再标记按钮")
        held=False
        while True:
            frame=capture()
            ending=bool(api.GetAsyncKeyState(FUNCTIONS[end_key])&0x8000)
            tagging=pixels and bool(api.GetAsyncKeyState(FUNCTIONS[anchor_key])&0x8000)
            down=ending or tagging or bool(api.GetAsyncKeyState(FUNCTIONS[mark_key])&0x8000)
            if down and not held:
                px,py=api.GetCursorPos()
                try:
                    s=mark(frame,((px-x)*1280//w,(py-y)*720//h),ending)
                    if tagging:
                        anchor=s
                        log(f"已标记副本，请指向本页按钮按 {mark_key}")
                        held=True
                        continue
                    if steps and locate(frame,steps[-1],unpack(steps[-1])) is not None:
                        raise ValueError("上个按钮仍可见，请先切换画面")
                    if ending:
                        save(groups[0],steps+[s])
                        log(f"已保存 {GROUPS[groups[0]]} · {len(steps)} 次点击")
                        return
                    if len(steps)>=100:
                        raise ValueError(f"已达 100 步，请按 {end_key} 结束")
                    if pixels:
                        if not anchor or not locate(frame,anchor,unpack(anchor)):
                            raise ValueError(f"请先在本页指向硬币记标题按 {anchor_key}")
                        if abs(anchor['x']-s['x'])<124 and abs(anchor['y']-s['y'])<48:
                            raise ValueError("标题和按钮应分开标记")
                        s['anchor']=anchor
                        anchor=None
                    steps.append(s)
                    log(f"已记录第 {len(steps)} 步，请手动点击")
                except ValueError as exc:
                    log(str(exc))
            held=down
