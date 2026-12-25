"""内置探索指南路线。每次操作前连续确认页面，操作后等待新页面。"""
from pathlib import Path
from time import monotonic
import re

import cv2 as cv
import numpy as np

from coffee import Vision

SIZE=(2048,1152)


class Guide:
    def __init__(self):
        self.tiles={}
        for path in (Path(__file__).parent/"assets"/"guide").glob("*.png"):
            name,x,y=path.stem.split("_")
            tile=cv.imdecode(np.frombuffer(path.read_bytes(),np.uint8),0)
            self.tiles[name]=(int(x),int(y),tile)
        self.rec=Vision().rec

    def read(self,box,pattern):
        x,y,r,b=box
        tile=self.frame[y:b,x:r]
        answers,_=self.rec([tile,255-tile])
        (a,p),(b,q)=answers
        if a==b and min(p,q)>.69 and re.fullmatch(pattern,a):
            return a

    def matches(self,*names):
        for name in names:
            x,y,t=self.tiles[name]
            h,w=t.shape
            region=self.gray[y-9:y+h+9,x-9:x+w+9]
            if cv.matchTemplate(region,t,cv.TM_CCOEFF_NORMED).max()<.78:
                return False
        return True

    def claimed_count(self):
        _,_,tick=self.tiles["claimed"]
        count=0
        for x in (729,987,1241,1496,1755):
            patch=self.gray[226:290,x-32:x+32]
            score=cv.matchTemplate(patch,tick,cv.TM_CCOEFF_NORMED).max()
            b,g,r=cv.split(self.frame[234:282,x-24:x+24])
            pink=(r>160)&(g<135)&(b>65)
            count+=int(score>.78 and pink.mean()>.12)
        return count

    def claim_status(self):
        if not self.matches("singleCost","doubleCost"):
            return "未核实领取费用"
        red=[]
        for name in ("singleCost","doubleCost"):
            x,y,t=self.tiles[name]
            h,w=t.shape
            b,g,r=cv.split(self.frame[y:y+h,x:x+w])
            red.append(((r>130)&(g<95)&(b<95)).mean()>.10)
        if all(red):
            return "普通 40、双倍 80 均标红，像素不足"
        if red[1]:
            return "双倍 80 标红，普通 40 需核对余额"
        return "普通 40、双倍 80，需核对余额"

    def detect(self,image):
        self.frame=cv.resize(image[:,:,:3],SIZE)
        self.gray=cv.cvtColor(self.frame,cv.COLOR_BGR2GRAY)
        if self.matches("exitTitle","exitSpace"):
            return "异象空间退出确认",None
        if self.matches("lowTitle","lowPixel"):
            return "本性像素不足",None
        if self.matches("guide","close","activityTab","activityIcon"):
            count=self.claimed_count()
            if count==5 and self.matches("fullScore"):
                return "活跃奖励已领完","100/100"
            return "每日活跃度",f"已确认 {count}/5 档对勾"
        if self.matches("confirm","consume","normal","twice"):
            return "本性像素领取确认",self.claim_status()
        if self.matches("pass","close","daily"):
            return "环期每日任务","全部领取按钮可见" if self.matches("all") else None
        if self.matches("theatre","cost","travel","forty"):
            return "胡迪尼的魔术舞台","40"
        if self.matches("domain","coinCard","domainCost","domainEnter"):
            if self.matches("coinTitle","coinSelected","levelVI"):
                domain="异象界域·硬币记 VI"
            elif self.matches("volumeTitle"):
                domain="异象界域·合订本"
            else:
                return "未知",None
            return domain,self.read((1690,55,1836,94),r"\d{1,4}/\d{2,4}")
        if self.matches("arenaExit","stageKey","gift"):
            return "领取纪念品","已靠近魔术帽，可按 F 交互"
        if self.matches("success") and (self.matches("leave") or self.matches("arenaExit")):
            marker=self.tiles["rewardMarker"][2]
            scores=cv.matchTemplate(self.gray[290:910,330:1720],marker,cv.TM_CCOEFF_NORMED)
            _,score,_,(x,_)=cv.minMaxLoc(scores)
            if score>=.82:
                offset=330+x+marker.shape[1]//2-SIZE[0]//2
                direction="正前方" if abs(offset)<90 else ("左前方" if offset<0 else "右前方")
                return "挑战成功",direction+"有奖励标记，请靠近后等待交互提示"
            return "挑战成功",None
        if self.matches("arenaExit","arenaHud"):
            if self.matches("arenaBonus","arenaZero"):
                return "副本起点","0/4"
            return "副本战斗",None
        if self.matches("leave","enemies"):
            return "副本战斗",None
        if self.matches("guide","close","stage","tasks","materialOff"):
            return "探索指南",None
        if self.matches("guide","close","pixel"):
            balance=self.read((1680,38,1834,78),r"\d{1,4}/\d{2,4}")
            if self.matches("exp","coin","go","guideTab"):
                return "硬币记入口",balance
            if self.matches("guideTab","exp"):
                return "材料分类",balance
            return "探索指南",balance
        if self.matches("f1","bag","menu") or self.matches("f1","bag","hud1","hud3","hud4") or (
            self.matches("hud1") and any(self.matches(k) for k in ("street2","hud2","menu"))
            and any(self.matches(k) for k in ("f1","bag","street3","hud3","street4","hud4"))):
            if self.matches("stageKey","stageLabel"):
                return "魔术舞台交互",None
            if self.matches("curtain","glove"):
                return "魔术舞台传送落点",None
            return "游戏主界面",None
        return "未知",None


def run_route(capture,act,log,preview,clock=monotonic):
    guide=Guide()
    previous=None
    acted=set()
    since=clock()
    while clock()-since<14:
        obs=guide.detect(capture())
        page,value=obs
        if page=="异象空间退出确认":
            log("已停在异象空间退出确认页，请核对奖励后手动选择，未发送输入")
            if preview:
                return
            # 退出后的观察阶段不再分派任何输入，避免回到主界面后再次打开指南。
            deadline=clock()+20
            world_frames=0
            while clock()<deadline:
                state,_=guide.detect(capture())
                if state in ("游戏主界面","魔术舞台交互","魔术舞台传送落点"):
                    world_frames+=1
                    if world_frames>=2:
                        log("已回到大世界，本轮结束，未重新进入副本")
                        return
                else:
                    world_frames=0
            log("退出确认后未观察到返回大世界，本轮停止")
            return
        if page=="本性像素不足":
            log("本性像素不足，停止硬币记，不补充像素、不重试")
            return
        if previous!=obs or page=="未知":
            previous=obs
            continue
        if page=="本性像素领取确认":
            log("领取奖励 · "+(value or "余额未知")+"，已停止，不领取、不补充")
            return
        if page in ("副本起点","副本战斗","挑战成功","领取纪念品"):
            log(page+" · "+(value+" · " if value else "")+"请手动操作，未发送输入")
            return
        if "异象界域·硬币记 VI" in acted:
            continue
        if page=="异象界域·硬币记 VI":
            log("已确认硬币记 VI，每次消耗 40 点")
            if not value:
                log("无法核对本性像素，已停止")
            elif int(value.split("/")[0])<40:
                log("本性像素 "+value+"，不足 40 点，跳过硬币记，不补充像素")
            elif preview:
                log("预览 · 本性像素 "+value+"，下一步进入硬币记 VI")
            else:
                log("本性像素 "+value+"，进入硬币记 VI，战斗需手动操作")
                act((1640,1044))
                acted.add(page)
                previous=None
                since=clock()
                continue
            return
        if "异象界域·合订本" in acted:
            continue
        if page=="异象界域·合订本":
            if not value:
                log("未能核对本性像素，停止选择副本")
                return
            if int(value.split("/")[0])<40:
                log("本性像素 "+value+"，不足 40 点，跳过硬币记")
                return
            log(("预览 · " if preview else "")+"当前为合订本，切换至硬币记")
            if preview:
                return
            act((170,451))
            acted.add(page)
            previous=None
            since=clock()
            continue
        if "魔术舞台交互" in acted:
            continue
        if page=="魔术舞台交互":
            log(("预览 · " if preview else "")+"按 F 打开胡迪尼的魔术舞台")
            if preview:
                return
            act("F")
            acted.add(page)
            previous=None
            since=clock()
            continue
        if page=="魔术舞台传送落点":
            log("已识别魔术舞台落点，请沿红毯靠近幕布，等待交互提示")
            return
        if "胡迪尼的魔术舞台" in acted:
            if page=="游戏主界面":
                log("已回到场景，请确认副本入口")
                return
            continue
        if "硬币记入口" in acted and page!="胡迪尼的魔术舞台":
            continue
        if page in acted:
            continue
        if page=="胡迪尼的魔术舞台":
            if "硬币记入口" not in acted or value!="40":
                log("无法核对硬币记来源及余额，未传送")
                return
            log("已确认胡迪尼的魔术舞台，传送一次")
            act((1755,1025))
            acted.add(page)
            previous=None
            since=clock()
            continue
        if page in ("每日活跃度","环期每日任务"):
            log(page+" · "+(value+"，" if value else "")+"请手动操作，未发送输入")
            return
        if page=="游戏主界面":
            action="F1"
            desc="打开探索指南"
        elif page=="探索指南":
            action=(113,350)
            desc="核对每日活跃奖励"
        elif page=="活跃奖励已领完":
            log("今日活跃度 100，五档奖励均已领取，跳过领取")
            action=(113,649)
            desc="打开材料分类"
        elif page=="硬币记入口":
            if not value:
                continue
            log("本性像素 "+value)
            if int(value.split("/")[0])<40:
                log("不足 40 点，跳过硬币记，不补充像素")
                return
            action=(1875,665)
            desc="前往硬币记"
        elif page=="材料分类":
            action=(340,172)
            desc="切换至经验及甲硬币"
        else:
            return
        if preview:
            log("预览 · "+page+" · 下一步"+desc)
            return
        log(desc)
        act(action)
        acted.add(page)
        previous=None
        since=clock()
    log("未确认下一页，已停止。请检查当前画面和游戏权限。")


def run_builtin(preview,stop,log,handle):
    from runtime import bind,mss
    window=bind(stop,log,handle)
    x,y,w,h=window.rect
    with mss() as camera:
        def capture():
            stop.wait(.22)
            window.guard()
            frame=np.asarray(camera.grab((x,y,x+w,y+h)))
            window.guard()
            return frame
        run_route(capture,lambda point:window.act(point,SIZE),log,preview)
