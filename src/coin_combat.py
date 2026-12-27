"""Hard Coin VI. Input script and its two visual boundaries."""
from base64 import b64decode
from combat import ZHENHONG_WALK,ZHENHONG_WALK_SECONDS

import cv2 as cv
import numpy as np

# 16x16 grayscale descriptor of the in-game slot portrait, calibrated at 2048x1152.
PORTRAIT=np.frombuffer(b64decode("Xz4iLygoR1Q5MDYwTDVKWVosNjcuOWNVWDk/OktAP0Y5NkJGR0M4RU03PDw+TTtVKyczMi85Oj1EPT9ITl1jhQ0lJicqKDQ5VWdpgnR6g3scLSEqLSxDVjQ+ST1PTkdEKS0iNTU2TGQ7PzxBUj03PS4pKzI7X2ScZlpVT0dmMzwwLzFFQUFGTGh3XWdkpiw5NTBBVz2DsMHLqrOTbmAnQzkkL0o9YNnd3+jo1sh9MW4wMCkvNFet3eHl4tXRTD5/JkkzJihUut3h4N7dsyw2gyZcUygzPJff4t7evVcqN34qaXxAO11flsveqGpBPEd4Qnt5UEA4KzdSdHZeSWtobg=="),np.uint8).reshape(16,16)
CENTERS=(259,400,541,682)


def active_zhenhong(frame):
    """Check a unique match at slot 3 and the white active-character arc."""
    gray=cv.cvtColor(frame[:,:,:3],cv.COLOR_BGR2GRAY)
    scores=[]
    for y in CENTERS:
        face=cv.resize(gray[y-27:y+27,1895:1949],(16,16),interpolation=cv.INTER_AREA)
        scores.append(cv.matchTemplate(face,PORTRAIT,cv.TM_CCOEFF_NORMED).item())
    if scores[2]<.88 or scores[2]-max(scores[:2]+scores[3:])<.12:
        return False
    yy,xx=np.ogrid[549:595,1872:1952]
    arc=np.abs(np.hypot(xx-1918,yy-548)-42)<3
    white=frame[549:595,1872:1952,:3].min(axis=2)>229
    return bool(white[arc].mean()>.35)


def end_signal(guide,image):
    """Only the victory/exit signals are polled while attacking."""
    guide.frame=cv.resize(image[:,:,:3],(2048,1152))
    guide.gray=cv.cvtColor(guide.frame,cv.COLOR_BGR2GRAY)
    if guide.matches("arenaExit") or guide.matches("leave"):
        if guide.matches("success") or guide.matches("stageKey","gift") or guide.victory_banner():
            return "win"
    elif guide.matches("bag","stageLabel") or guide.matches("f1","bag","menu"):
        return "outside"
    return None


def fight(act,signal,clock,duration,limit,log):
    """No access to screenshots, navigation, or payment. One E, then basic attacks."""
    deadline=clock()+duration
    log(f"确认 3 号位真红在场，按住 W 前进 {ZHENHONG_WALK_SECONDS} 秒")
    act(ZHENHONG_WALK)
    if clock()>=deadline:
        return "timeout"
    act("E")
    log("已释放 E，持续普攻，等待战斗结束信号")
    for _ in range(limit-1):
        result=signal()
        if result:
            return result
        if clock()>=deadline:
            return "timeout"
        act("普攻")
    return signal() or "limit"
