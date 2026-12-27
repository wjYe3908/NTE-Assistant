"""Post-payment controls in the 2048 x 1152 observation space."""
from dataclasses import dataclass
import re
import cv2 as cv
import numpy as np


@dataclass
class RunReceipt:
    attempts: int=0
    requested: int=0
    panels: int=0
    returned: bool=False
    activity_before: int | None=None
    activity_after: int | None=None

    last_reward: str=""

    def summary(self):
        if not self.attempts:
            return ""
        state="已返回大世界" if self.returned else "未确认返回"
        score=""
        if self.activity_before is not None:
            after=self.activity_after if self.activity_after is not None else "未确认"
            score=f" · 活跃度 {self.activity_before} → {after}"
        observed=self.last_reward or "到账未核实"
        return (f"尝试领取 {self.attempts} 次，共 {self.requested} 点 · 识别结算 {self.panels} 次"
                f" · {state} · {observed}{score}")


@dataclass(frozen=True)
class ResultPanel:
    leave: tuple
    repeat: tuple
    # Pixel coordinates are derived from the current button contours.
    def agrees(self,other):
        return isinstance(other,ResultPanel) and all(abs(a-b)<=3 for a,b in
            zip(self.leave+self.repeat,other.leave+other.repeat))


def button_text(crop,recognize):
    """Read only dark lettering within the button, excluding the rounded outline."""
    h,w=crop.shape[:2]
    inner=crop[h//6:h-h//6,w//10:w-w//10]
    ink=(np.max(inner,axis=2)<105).astype(np.uint8)
    count,labels,stats,_=cv.connectedComponentsWithStats(ink)
    mask=np.zeros_like(ink)
    for i in range(1,count):
        x,y,cw,ch,area=stats[i]
        if area>=4 and x>0 and x+cw<ink.shape[1] and cw<=h and ch<=.65*h:
            mask[labels==i]=255
    x,y,cw,ch=cv.boundingRect(mask)
    if not (.19*h<=ch<.69*h and .12*w<=cw<=.8*w):
        return ""
    glyphs=cv.copyMakeBorder(mask[y:y+ch,x:x+cw],4,4,6,6,cv.BORDER_CONSTANT,value=0)
    sample=cv.cvtColor(glyphs,cv.COLOR_GRAY2BGR)
    original=inner[max(y-5,0):y+ch+5,max(x-6,0):x+cw+6]
    readings,_=recognize([sample,255-sample,original])
    words={word.strip() for word,_ in readings}
    # Short Chinese labels have lower mean scores. Require unanimous readings
    # of the original and both binary polarities, then match exact pairs.
    scores=[score for _,score in readings]
    if len(readings)==3 and len(words)==1 and min(scores)>=.45 and sum(scores)/3>=.55:
        return words.pop()
    return ""


def buttons(image,top,bottom,recognize):
    strip=image[top:bottom]
    b,g,r=cv.split(strip)
    white=(strip.min(axis=2)>=165)&(np.ptp(strip,axis=2)<42)
    pink=(r>=185)&(b>=62)&(g<130)&(r.astype(int)-g>75)
    for mask in (white,pink):
        mask=cv.morphologyEx(mask.astype(np.uint8),cv.MORPH_CLOSE,np.ones((5,7),np.uint8))
        contours,_=cv.findContours(mask,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            x,y,w,h=cv.boundingRect(contour)
            if not (200<=w<=475 and 45<=h<=106 and 3<=w/h<=9 and cv.contourArea(contour)>.77*w*h):
                continue
            if y==0 or y+h>=bottom-top:
                continue
            word=button_text(strip[y:y+h,x:x+w],recognize)
            if word:
                yield word,(x+w//2,top+y+h//2),w,h


def result_panel(image,recognize):
    if not isinstance(image,np.ndarray) or image.shape!=(1152,2048,3):
        return None
    matches=list(buttons(image,884,1095,recognize))
    if len(matches)!=2:
        return None
    (left,a,w,h),(right,b,v,k)=sorted(matches,key=lambda item:item[1][0])
    if re.fullmatch(r"退出[(（](?:[1-9][0-9]?|[12][0-9]{2}|300)s[)）]",left):
        left="退出"
    if left not in ("退出","退出挑战","离开","离开副本","退出副本","退出异象空间","退出界域","返回大世界"):
        return None
    if right not in ("再次挑战","重新挑战","继续挑战","再来一次","再次进入","再战一次"):
        return None
    if abs(a[1]-b[1])>6 or abs(h-k)>8 or abs(w-v)>55:
        return None
    if not (805<=a[0]+w/2<=1000 and 1290<=b[0]+v/2<=1490 and 930<=a[1]<=1050):
        return None
    return ResultPanel(a,b)


def exit_target(image,recognize):
    if not isinstance(image,np.ndarray) or image.shape!=(1152,2048,3):
        return None
    candidates=list(buttons(image,644,864,recognize))
    if len(candidates)!=2:
        return None
    (left,a,_,h),(right,b,_,k)=sorted(candidates,key=lambda item:item[1][0])
    if left not in ("取消","返回","继续挑战") or right not in ("确定","确认","退出","确认退出","确定退出"):
        return None
    if 600<a[0]<980 and 1068<b[0]<1448 and abs(a[1]-b[1])<=6 and abs(h-k)<=8:
        return b

def reward_text(guide):
    """Read the single-item result for logging only, never authorize input."""
    if guide.read((930,263,1116,320),"获得道具")!="获得道具":
        return ""
    amount=guide.read((968,645,1073,679),r"[1-9][0-9]{4,5}")
    balance=guide.read((1246,903,1367,938),r"[0-9]{1,3}/360")
    if amount and balance and int(balance.split("/")[0])<=360:
        return f"结算显示奖励 {int(amount):,} · 剩余本性像素 {balance}"
    return ""
