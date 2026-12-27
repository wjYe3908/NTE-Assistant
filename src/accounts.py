"""Local account matching. No credentials or full UID in persistent storage."""
from hashlib import sha256
import re
import cv2 as cv
import numpy as np


def fingerprint(uid):
    if not isinstance(uid,str) or not re.fullmatch("[0-9]{8,13}",uid):
        raise ValueError("UID 需为 8–13 位数字")
    return sha256(("NTE-Assistant/uid/"+uid).encode("ascii")).hexdigest()


def read_uid(corner,rec):
    gray=cv.cvtColor(corner[:,:,:3],cv.COLOR_BGR2GRAY)
    scale=650/gray.shape[1]
    gray=cv.resize(gray,None,fx=scale,fy=scale,interpolation=cv.INTER_CUBIC)
    crops=[]
    seen=set()
    # The white outline can merge with bright scenery at the screen edge.
    for level in (170,190,210):
        mask=(gray>=level).astype(np.uint8)
        merged=cv.morphologyEx(mask,cv.MORPH_CLOSE,np.ones((3,23),np.uint8))
        for x,y,w,h,area in cv.connectedComponentsWithStats(merged)[2][1:]:
            if not (10<=h<=41 and 5<w/h<16 and 100<=w<=410 and x<200):
                continue
            if any(max(abs(x-a),abs(y-b),abs(w-c),abs(h-d))<=2 for a,b,c,d in seen):
                continue
            seen.add((x,y,w,h))
            tile=gray[max(0,y-4):y+h+4,max(0,x-6):x+w+6]
            tile=cv.cvtColor(tile,cv.COLOR_GRAY2BGR)
            crops.extend([tile,255-tile])
    if not crops or len(crops)>12:
        return None
    readings,_=rec(crops)
    found=set()
    for (a,p),(b,q) in zip(readings[::2],readings[1::2]):
        def parse(s):
            match=re.fullmatch(r"UID[:：]?([0-9]{8,13})","".join(s.upper().split()))
            return match[1] if match else None
        uid=parse(a)
        if uid and uid==parse(b) and min(p,q)>=.78:
            found.add(uid)
    return found.pop() if len(found)==1 else None


def verify_frames(capture,rec,expected):
    first=None
    for _ in range(3):
        uid=read_uid(capture(),rec)
        if not uid:
            raise ValueError("未确认左下角 UID，请回到大世界并检查遮挡。未执行任务。")
        key=fingerprint(uid)
        if first is not None and first!=key:
            raise ValueError("连续识别结果不一致，请稍后重试。")
        first=key
        if expected is not None and key!=expected:
            raise ValueError("当前 UID 与配置绑定的账号不符，未执行任务。")


    return first,uid[-4:]


def verify_account(stop,handle,expected):
    from runtime import Window,mss
    from coffee import Vision
    window=Window(stop,handle)
    x,y,w,h=window.rect
    with mss() as camera:
        def capture():
            stop.wait(.18)
            window.guard()
            frame=np.asarray(camera.grab((x,y+int(h*.91),x+int(w*.32),y+h)))
            window.guard()
            return frame
        result=verify_frames(capture,Vision().rec,expected)
        window.guard()
        return result


def detect_current(stop,handle):
    from runtime import bind
    bind(stop,lambda _:None,handle)
    return verify_account(stop,handle,None)
