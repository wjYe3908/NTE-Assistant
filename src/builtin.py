"""内置探索指南路线。每次操作前连续确认页面，操作后等待新页面。"""
from pathlib import Path
from time import monotonic
import re

import cv2 as cv
import numpy as np

from coffee import Vision
from activity import mission_button
from income import collect_income
from plans import Plan, IncomeOnly, ZHENHONG
import coin_combat
from combat import CombatScript, Rotation
from page_wait import PageWait
from settlement import result_panel,exit_target,reward_text

SIZE=(2048,1152)
MILESTONES=(729,987,1241,1496,1755)


def combat_hud(guide):
    if guide.matches("arenaExit","arenaHud"):
        return True
    if not guide.matches("arenaExit","leave",threshold=.71):
        return False
    if not guide.matches("arenaHud",threshold=.47):
        return False
    label=guide.frame[319:355,83:239]
    pair=guide.rec([label,255-label])[0]
    return len(pair)==2 and all(word.strip()=="剩余敌人数" and score>.73 for word,score in pair)


class Guide:
    def __init__(self):
        self.tiles={}
        for path in (Path(__file__).parent/"assets"/"guide").glob("*.png"):
            name,x,y=path.stem.split("_")
            tile=cv.imdecode(np.frombuffer(path.read_bytes(),np.uint8),0)
            self.tiles[name]=(int(x),int(y),tile)
        # The 2560-wide reference includes scenery either side of the diamond.
        self.reward_icon=cv.resize(self.tiles["rewardIcon"][2][4:-3,18:-17],None,fx=.8,fy=.8)
        self.rec=Vision().rec

    def read(self,box,pattern):
        x,y,r,b=box
        tile=self.frame[y:b,x:r]
        answers,_=self.rec([tile,255-tile])
        (a,p),(b,q)=answers
        if a==b and min(p,q)>.69 and re.fullmatch(pattern,a):
            return a

    def activity_score(self):
        # Single zero or a multiple of ten. OCR includes a blank token.
        tile=self.frame[217:294,377:524]
        mask=(np.min(tile,axis=2)>165).astype(np.uint8)
        stats=cv.connectedComponentsWithStats(mask)[2][1:]
        digits=[(x,y,w,h) for x,y,w,h,area in stats if h>=31 and area>=140]
        if len(digits) not in (1,2):
            return
        if len(digits)==2:
            # A few bright background pixels can push the tight box to the ROI edge.
            (a,p),(b,q)=self.rec([tile,255-tile])[0]
            if a.strip()==b.strip() and min(p,q)>.63 and re.fullmatch("[1-9]0",a.strip()):
                return a.strip()
        x,y,w,h=cv.boundingRect(mask)
        if x<2 or y<2 or x+w+2>147 or y+h+2>77 or not .38<w/h<2.3:
            return
        crop=tile[y-2:y+h+2,x-2:x+w+2]
        (a,p),(b,q)=self.rec([crop,255-crop])[0]
        if len(digits)==1:
            return "0" if a==b=="0" and min(p,q)>.46 and w/h<.88 else None
        if a==b and min(p,q)>.62 and re.fullmatch("[1-9]0",a):
            return a

    def matches(self,*names,threshold=.78):
        for name in names:
            x,y,t=self.tiles[name]
            h,w=t.shape
            region=self.gray[y-9:y+h+9,x-9:x+w+9]
            if cv.matchTemplate(region,t,cv.TM_CCOEFF_NORMED).max()<threshold:
                return False
        return True

    def victory_banner(self):
        # First victory banner appears below the permanent result header.
        for tile in (self.frame[224:281,933:1109],self.frame[348:410,923:1117]):
            pair=self.rec([tile,255-tile])[0]
            if len(pair)==2 and all(s.strip()=="挑战成功" and p>.73 for s,p in pair):
                return True
        return False

    def arena_start(self):
        if not self.matches("arenaZero"):
            return False
        if self.matches("arenaBonus"):
            return True
        # Spawn camera can pan horizontally while the HUD stays fixed.
        x,y,tile=self.tiles["arenaBonus"]
        h,w=tile.shape
        region=self.gray[y-24:y+h+24,x-90:x+w+90]
        if cv.matchTemplate(region,tile,cv.TM_CCOEFF_NORMED).max()<.83:
            # Retry resets camera pitch. The sign moves down and shrinks above the steps.
            zone=self.gray[:570,730:1350]
            if not any(cv.matchTemplate(zone,cv.resize(tile,None,fx=k,fy=k),
                        cv.TM_CCOEFF_NORMED).max()>=.68 for k in (.92,.96,1,.88,1.04)):
                return False
            for left in (710,1190):
                b,g,r=cv.split(self.frame[750:900,left:left+120])
                if ((r>65)&(r>g*1.8)&(r>b*1.6)).mean()<.65:
                    return False
            return True
        for left in (740,1190):
            b,g,r=cv.split(self.frame[540:720,left:left+120])
            if ((r>65)&(r>g*1.8)&(r>b*1.6)).mean()<.55:
                return False
        return True

    def stage_prompt(self):
        # At close range the moving glove covers F1. Verify the actual interaction.
        if not (self.matches("bag") and (self.matches("hud3") or self.matches("hud4"))
                and self.matches("stageLabel",threshold=.80)
                and self.matches("stageKey",threshold=.66)):
            return False
        tile=self.frame[611:647,1277:1473]
        pair=self.rec([tile,255-tile])[0]
        return len(pair)==2 and all(s.strip()=="胡迪尼的魔术舞台" and p>=.76 for s,p in pair)

    def stage_front(self):
        # Check two red curtain panels flanking the character before matching the drapes.
        for x in (880,1140):
            b,g,r=cv.split(self.frame[306:507,x:x+40])
            if ((r>95)&(r.astype(int)>g.astype(int)*1.5)&(r.astype(int)>b.astype(int)*1.4)).mean()<.42:
                return False
        tile=self.tiles["curtain"][2]
        for scale in (1,.97,1.03,1.07,1.11,1.16,1.22,1.28,1.35,1.42,1.5,1.6,1.7):
            sample=cv.resize(tile,None,fx=scale,fy=scale)
            height,width=sample.shape
            _,score,_,(u,v)=cv.minMaxLoc(cv.matchTemplate(self.gray[:450,691:1357],sample,cv.TM_CCOEFF_NORMED))
            if score>=.82 and abs(691+u+width/2-1024)<=74 and v+height/2<330:
                return True
        return False

    def claimed_count(self):
        _,_,tick=self.tiles["claimed"]
        count=0
        self.missing=[]
        for x in MILESTONES:
            patch=self.gray[226:290,x-32:x+32]
            score=cv.matchTemplate(patch,tick,cv.TM_CCOEFF_NORMED).max()
            b,g,r=cv.split(self.frame[234:282,x-24:x+24])
            pink=(r>160)&(g<135)&(b>65)
            if score>.78 and pink.mean()>.12:
                count+=1
            else:
                self.missing.append(x)
        return count

    def activity_target(self):
        # Only consider compact, centered bright shapes in known slots at full score.
        if not self.missing or not self.matches("fullScore"):
            return None
        for x in self.missing:
            crop=self.frame[230:286,x-28:x+28]
            white=(crop.min(axis=2)>=240).astype(np.uint8)
            if not .055<white.mean()<.62:
                return None
            mask=cv.morphologyEx(white,cv.MORPH_CLOSE,np.ones((5,5),np.uint8))
            _,_,stats,centers=cv.connectedComponentsWithStats(mask)
            targets=[i for i,(_,_,w,h,area) in enumerate(stats[1:],1)
                     if 10<=w<=49 and 10<=h<=49 and area>=135
                     and abs(centers[i][0]-28)<=9 and abs(centers[i][1]-28)<=9]
            if len(targets)!=1:
                return None
        return self.missing[-1],258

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

    def payment_target(self,cost):
        # Locate both button captions and prices afresh. A missing red warning
        # alone is not evidence that a price is enabled.
        if cost not in (40,80) or not self.matches("confirm","consume"):
            return None
        offsets=[]
        targets={}
        for name in ("normal","twice","singleCost","doubleCost"):
            x,y,tile=self.tiles[name]
            h,w=tile.shape
            region=self.gray[y-9:y+h+9,x-9:x+w+9]
            _,score,_,(dx,dy)=cv.minMaxLoc(cv.matchTemplate(region,tile,cv.TM_CCOEFF_NORMED))
            if score<.82:
                return None
            offsets.append((dx-9,dy-9))
            x,y=x+dx-9,y+dy-9
            patch=self.frame[y:y+h,x:x+w]
            if name.endswith("Cost"):
                strokes=patch[tile>=85]
                neutral=(strokes.min(axis=1)>150)&(np.ptp(strokes,axis=1)<48)
                red=(strokes[:,2]>130)&(strokes[:,1]<95)&(strokes[:,0]<95)
                if neutral.mean()<.65:
                    if not (cost==40 and name=="doubleCost" and red.mean()>.65):
                        return None
            else:
                if np.median(patch[tile>180])<155 or np.median(patch[tile<70])>100:
                    return None
                targets[name]=(x+w//2,y+h//2)
        if np.ptp(offsets,axis=0).max()>3:
            return None
        return targets["normal" if cost==40 else "twice"]

    def detect(self,image):
        self.hat_offset=None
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
            target=self.activity_target()
            if target:
                return "活跃奖励候选",target
            detail=f"已确认 {count}/5 档对勾"
            if not self.matches("fullScore"):
                score=self.activity_score()
                if score and int(score)>=20*count:
                    detail=f"活跃度 {score}/100 · "+detail
            return "每日活跃度",detail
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
        exit_visible=self.matches("leave") or self.matches("arenaExit")
        early_win=False
        if exit_visible and not self.matches("success") and not self.matches("arenaHud"):
            early_win=self.victory_banner()
        if exit_visible and (early_win or self.matches("success")):
            marker=self.tiles["rewardMarker"][2]
            scores=cv.matchTemplate(self.gray[290:910,330:1720],marker,cv.TM_CCOEFF_NORMED)
            _,score,_,(x,y)=cv.minMaxLoc(scores)
            cx=330+x+marker.shape[1]//2
            cy=290+y+marker.shape[0]//2
            # Require both independent templates to agree before using a faint marker.
            icon=self.reward_icon
            _,strength,_,(ix,iy)=cv.minMaxLoc(cv.matchTemplate(
                self.gray[290:910,330:1720],icon,cv.TM_CCOEFF_NORMED))
            corroborated=(strength>=.59 and score>=.64 and
                          abs(ix+330+icon.shape[1]//2-cx)<=5 and
                          abs(iy+290+icon.shape[0]//2-cy)<=5)
            distance=None
            if score>=.64 and 350<=cy<=835 and abs(cx-1024)<370:
                distance=self.read((cx-20,cy-46,cx+21,cy-21),r"(?:[1-9]|1[0-5])m")
                if not distance:
                    tile=self.frame[cy-46:cy-21,cx-20:cx+21]
                    pair=self.rec([tile,255-tile])[0]
                    if (len(pair)==2 and pair[0][0]==pair[1][0] and min(p for _,p in pair)>.56
                            and re.fullmatch(r"(?:[1-9]|1[0-5])m",pair[0][0])):
                        distance=pair[0][0]
            if score>=.82 or distance or corroborated or (early_win and score>=.72 and abs(cx-1024)<90):
                offset=cx-SIZE[0]//2
                if distance or corroborated:
                    self.hat_offset=offset
                direction="正前方" if abs(offset)<90 else ("左前方" if offset<0 else "右前方")
                return "挑战成功",direction+"有奖励标记，请靠近后等待交互提示"
            return "挑战成功",None
        if combat_hud(self):
            if self.arena_start():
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
        if self.stage_prompt():
            return "魔术舞台交互",None
        if self.matches("f1","bag","menu") or self.matches("f1","bag","hud1","hud3","hud4") or (
            # A notification badge can cover both Esc and the F1 border.
            self.matches("f1","bag",threshold=.89) and self.matches("hud3","hud4")) or (
            self.matches("hud1") and any(self.matches(k) for k in ("street2","hud2","menu"))
            and any(self.matches(k) for k in ("f1","bag","street3","hud3","street4","hud4"))):
            if self.matches("stageKey","stageLabel"):
                return "魔术舞台交互",None
            if self.matches("curtain","glove") or self.stage_front():
                return "魔术舞台传送落点",None
            return "游戏主界面",None
        return "未知",None


def stage_for(page,plan):
    if page in ("游戏主界面","探索指南","每日活跃度","活跃奖励候选","活跃奖励已领完","环期每日任务"):
        return 0 if plan.activity and not plan.coin_first else 1
    if page in ("硬币记入口","材料分类","胡迪尼的魔术舞台","魔术舞台传送落点"):
        return 1 if plan.travel else 2
    if page in ("魔术舞台交互","异象界域·合订本","异象界域·硬币记 VI","本性像素不足"):
        return 2
    if page in ("副本起点","副本战斗","挑战成功","领取纪念品","本性像素领取确认","异象空间退出确认"):
        return 3


def after_payment(guide,capture,act,log,clock,plan,progress,completed,costs,receipt=None):
    """No re-payment or blind ESC. Only advance from an observed result screen."""
    def report(label):
        log(label)
        if progress:
            progress(3,label)
    wait=PageWait(plan,clock,log,3,seconds=min(plan.wait_seconds(3),12))
    last=None
    streak=0
    last_reward=""
    while wait.active():
        if wait.fresh:
            streak=0
            last=None
        page,_=guide.detect(capture())
        if page=="本性像素不足":
            log("领取时提示像素不足，未补充，不再尝试")
            return "已跳过"
        if page in ("本性像素领取确认","异象空间退出确认","游戏主界面","魔术舞台交互","魔术舞台传送落点"):
            last=None
            streak=0
            continue
        panel=result_panel(guide.frame,guide.rec)
        if not panel:
            last=None
            streak=0
            continue
        streak=streak+1 if panel.agrees(last) else 1
        last=panel
        if streak==2:
            last_reward=reward_text(guide)
        if streak<3:
            continue
        observed=last_reward if last_reward and last_reward==reward_text(guide) else ""
        if receipt:
            receipt.panels+=1
            receipt.last_reward=observed
        report(f"第 {completed} 局 · 已识别结算选项")
        if observed:
            log(observed)
        elif receipt and receipt.attempts:
            log(f"已尝试领取合计 {sum(costs[:completed])} 点，未核实实际扣款或奖励到账")
        repeat=completed<len(costs)
        if not repeat and not plan.leave:
            log("本轮已达局数或预算上限，请手动核对并退出")
            return "待接管"
        act(panel.repeat if repeat else panel.leave)
        log("已点击再次挑战，等待副本起点" if repeat else "已点击退出，等待大世界")
        break
    else:
        log("尚未核实到账，未识别稳定结算选项，请手动确认，不会重复点击")
        return "待接管"
    wait.reset(3,seconds=max(20,plan.wait_seconds(3)))
    confirmed=False
    stable=0
    last=None
    while wait.active():
        if wait.fresh:
            stable=0
            last=None
        page,_=guide.detect(capture())
        if page in ("本性像素不足","本性像素领取确认"):
            log("再次出现费用提示，停止操作，不重试")
            return "待接管"
        if repeat:
            if page=="异象空间退出确认":
                return "待接管"
            stable=stable+1 if page=="副本起点" and guide.matches("arenaZero") and combat_hud(guide) else 0
            if stable>=2:
                return "再次挑战"
        elif page=="异象空间退出确认" and not confirmed:
            stable=0
            target=exit_target(guide.frame,guide.rec)
            if target and target==last:
                act(target)
                confirmed=True
                log("已确认退出异象空间，等待返回大世界")
            last=target
        else:
            last=None
            stable=stable+1 if page in ("游戏主界面","魔术舞台传送落点","魔术舞台交互") else 0
            if stable>=2:
                if receipt:
                    receipt.returned=True
                report(f"已返回大世界 · 观察到 {completed} 次结算")
                return "已结束"
    log("未确认下一局起点或返回大世界，停止并交还操作")
    return "待接管"


def partial_score(detail):
    match=re.fullmatch(r"活跃度 ([1-9]?0)/100 · 已确认 ([0-4])/5 档对勾",detail or "")
    if match and int(match[1])>=20*int(match[2]):
        return int(match[1])


def collect_points(guide,capture,act,log,clock,plan,obs,preview=False):
    """Only advance on a new stable score. No retries on the same reading."""
    for _ in range(5):
        before=partial_score(obs[1])
        if before is None:
            log("未读到可靠的活跃度，未领取积分")
            return None
        found,target=mission_button(guide.frame,guide.rec)
        if not found:
            log(f"活跃度 {before}，未见可领取的任务积分")
            return obs
        if not target:
            log("发现粉色按钮，但未能核对领取文字或任务进度，请手动核对")
            return None
        for _ in range(2):
            if guide.detect(capture())!=obs or mission_button(guide.frame,guide.rec)!=(True,target):
                log("任务积分按钮或分数发生变化，停止点击")
                return None
        if preview:
            log(f"预览 · 活跃度 {before}，可尝试领取任务积分，未点击")
            return None
        log(f"活跃度 {before}，尝试领取任务积分")
        act(target)
        wait=PageWait(plan,clock,log,0)
        previous=None
        while wait.active():
            if wait.fresh:
                previous=None
            current=guide.detect(capture())
            page,value=current
            if current==previous:
                if page in ("活跃奖励已领完","活跃奖励候选"):
                    log("领取后确认活跃度 100")
                    return current
                if page=="每日活跃度":
                    score=partial_score(value)
                    if score is not None and score>before:
                        log(f"任务积分复核 · {before} → {score}")
                        obs=current
                        break
                elif page!="未知":
                    log("已离开活跃度页，请接管")
                    return None
            previous=current
        else:
            log("未确认活跃度上升，不重复领取，请手动核对")
            return None
    log("本次任务积分领取已达五次，请手动核对")
    return None


def recheck_activity(guide,capture,act,log,clock,plan,progress,receipt,*,closing=False):
    """Terminal pass. Never dispatch back into travel, combat or payment."""
    if progress:
        progress(0,"核对每日活跃度")
    previous=None
    opened=selected=attempted=False
    wait=PageWait(plan,clock,log,0)
    while wait.active():
        if wait.fresh:
            previous=None
        obs=guide.detect(capture())
        page,value=obs
        if obs!=previous or page=="未知":
            previous=obs
            continue
        if page in ("异象界域·合订本","异象界域·硬币记 VI") and closing and not opened and not selected:
            continue
        if not attempted and page=="每日活跃度" and plan.mission_points:
            if receipt and receipt.activity_before is None:
                receipt.activity_before=partial_score(value)
            obs=collect_points(guide,capture,act,log,clock,plan,obs)
            if not obs:
                return "待接管"
            page,value=obs
        if attempted and page!="活跃奖励已领完":
            continue
        if page in ("游戏主界面","魔术舞台传送落点","魔术舞台交互"):
            if opened or selected:
                continue
            opened=True
            log("复查活跃度 · 打开探索指南")
            act("F1")
        elif page in ("探索指南","材料分类","硬币记入口"):
            if selected:
                continue
            selected=True
            act((113,350))
        elif page=="每日活跃度":
            if receipt:
                receipt.activity_after=partial_score(value)
            log(f"复查 · {value}，请手动核对任务与奖励。本轮不再进本。")
            return "待接管"
        elif page in ("活跃奖励已领完","活跃奖励候选"):
            if receipt:
                receipt.activity_after=100
            if page=="活跃奖励已领完":
                log("复查 · 活跃度 100，已确认五档对勾")
                return "已结束"
            if not plan.claim_activity:
                log("复查 · 活跃度 100，请手动领取奖励")
                return "待接管"
            attempted=True
            log("复查 · 活跃度 100，尝试领取一次，等待五档对勾")
            act(value)
        else:
            break
        previous=None
        wait.reset(0)
    log("复查未确认五档对勾，已停止，请手动核对")
    return "待接管"


def run_route(capture,act,log,preview,clock=monotonic,*,shop_overlay=None,activity_only=False,plan=None,progress=None,balance=None,receipt=None,cooldowns=None):
    plan=Plan(travel=False,enter=False,rewards=False) if activity_only else (plan or Plan())
    if not plan.enabled():
        log("当前配置没有启用任务")
        return
    if preview:
        cooldowns=None
    if cooldowns:
        plan=cooldowns.prepare(plan,log)
        if plan is None:
            return "已跳过"
    guide=Guide()
    income_pending=plan.income and plan.activity
    if income_pending:
        if shop_overlay:
            shop_overlay(True)
        try:
            result=collect_income(guide,capture,act,log,preview,clock,plan,progress)
        finally:
            if shop_overlay:
                shop_overlay(False)
        if result=="已结束" and cooldowns:
            cooldowns.complete("income",log)
        if result!="已结束" or isinstance(plan,IncomeOnly):
            return result
    previous=None
    acted=set()
    deferred=plan.coin_first
    def finish_activity(closing=False):
        result=recheck_activity(guide,capture,act,log,clock,plan,progress,receipt,closing=closing)
        if result=="已结束" and cooldowns:
            cooldowns.complete("activity",log)
        return result

    def skip_coin(page):
        if not deferred:
            return "已跳过"
        log("跳过副本，继续核对每日活跃度")
        if preview:
            return "预览"
        closing=page in ("异象界域·合订本","异象界域·硬币记 VI")
        if closing:
            act("ESC")
        return finish_activity(closing)

    steps=hat_steps=0
    side_steps=0
    sampled_offset=None
    prior_offset=None
    waiting_for_prompt=0
    waiting_for_result=0
    combat_start=None
    price=0
    costs=()
    completed=0
    payment_deadline=0
    watching=None
    witnessed_start=witnessed_win=False
    rotation=None
    animation_until=0
    wait=PageWait(plan,clock,log)
    while wait.active():
        if wait.fresh:
            previous=None
        obs=guide.detect(capture())
        page,value=obs
        if "异象界域·硬币记 VI" in acted and page in ("游戏主界面","魔术舞台传送落点","魔术舞台交互"):
            if previous==obs:
                log("已返回副本外，结束本轮。下次请从魔术舞台门口启动。")
                return "待接管"
            previous=obs
            continue
        if income_pending:
            # The world may still have a stage F prompt after closing F5.
            if page in ("魔术舞台传送落点","魔术舞台交互"):
                obs=("游戏主界面",None)
                page,value=obs
            elif page in ("硬币记入口","材料分类"):
                obs=("探索指南",None)
                page,value=obs
            elif page in ("每日活跃度","活跃奖励候选","活跃奖励已领完"):
                if obs==previous:
                    income_pending=False
            elif page not in ("游戏主界面","探索指南","未知"):
                log("未确认一咖舍后的活跃度页，已停止")
                return "待接管"
        tab=wait.observe(obs,obs==previous)
        if tab and not preview:
            act(tab)
            previous=None
            continue
        if preview and page in ("未知","挑战成功"):
            panel=result_panel(guide.frame,guide.rec)
            if panel:
                state,_=guide.detect(capture())
                if state in ("未知","挑战成功") and panel.agrees(result_panel(guide.frame,guide.rec)):
                    log("预览 · 已匹配结算页的退出和再次挑战按钮。未核实到账，未点击。")
                    return "预览"
                previous=None
                continue
        if balance and obs==previous and page in ("探索指南","材料分类","硬币记入口","异象界域·合订本","异象界域·硬币记 VI"):
            if isinstance(value,str) and re.fullmatch(r"\d{1,4}/\d{2,4}",value):
                balance(value)
        if progress and (obs==previous or page in ("本性像素不足","异象空间退出确认")):
            stage=stage_for(page,plan)
            if stage is not None:
                progress(stage,page)
        if "等待五档对勾" in acted and page!="活跃奖励已领完":
            previous=obs
            continue
        if not plan.rewards and page in ("副本战斗","副本起点","挑战成功","领取纪念品","本性像素领取确认","异象空间退出确认"):
            log("副本阶段结束，结算识别未启用")
            return
        if not plan.enter and page in ("魔术舞台交互","异象界域·合订本","异象界域·硬币记 VI"):
            log("进入副本未启用，未操作舞台")
            return
        if not plan.travel and page in ("硬币记入口","材料分类","胡迪尼的魔术舞台"):
            log("硬币记导航未启用，未传送")
            return
        if not (plan.activity or plan.travel) and page in ("游戏主界面","探索指南","每日活跃度","活跃奖励已领完","活跃奖励候选"):
            log("请从已启用任务的起始画面运行")
            return
        if activity_only and page not in ("游戏主界面","探索指南","活跃奖励已领完","每日活跃度","未知"):
            log("仅检查活跃度，请从大世界或探索指南首页启动")
            return
        if page=="异象空间退出确认":
            log("已停在异象空间退出确认页，请核对奖励后手动选择，未发送输入")
            if preview:
                if exit_target(guide.frame,guide.rec):
                    log("预览 · 退出确认页已匹配取消与确认按钮，未点击")
                return
            # 退出后的观察阶段不再分派任何输入，避免回到主界面后再次打开指南。
            returning=PageWait(plan,clock,log,3,seconds=max(20,plan.stage_waits[3]))
            world_frames=0
            while returning.active():
                if returning.fresh:
                    world_frames=0
                state,_=guide.detect(capture())
                if state in ("游戏主界面","魔术舞台交互","魔术舞台传送落点"):
                    world_frames+=1
                    if world_frames>=2:
                        log("已回到大世界，本轮结束，未重新进入副本")
                        return
                else:
                    world_frames=0
            log("退出确认后未观察到返回大世界，本轮停止")
            return "超时"
        if page=="本性像素不足":
            log("本性像素不足，停止硬币记，不补充像素、不重试")
            return "已跳过"
        if price and clock()>payment_deadline:
            log("进场余额已超过四分钟，停止自动领取，请重新核对余额")
            return "待接管"
        if page=="本性像素领取确认":
            acted.add("已见费用")
        elif "打开领取" in acted or "已见费用" in acted:
            previous=None
            continue
        if steps and "魔术舞台交互" not in acted and page!="魔术舞台交互" and (
                waiting_for_prompt or page!="魔术舞台传送落点"):
            # The character can obscure the curtain while the F hint fades in.
            # Once tracking is lost never walk again, only wait for the named prompt.
            if page in ("游戏主界面","未知","魔术舞台传送落点") and waiting_for_prompt<9:
                if not waiting_for_prompt:
                    log("已停止移动，等待舞台交互提示")
                waiting_for_prompt+=1
                previous=None
                continue
            log("幕布定位丢失，已停止移动，请手动靠近")
            return "待接管"
        if hat_steps and page not in ("挑战成功","领取纪念品","本性像素领取确认"):
            log("奖励标记丢失，已停止移动")
            return "待接管"
        if page in ("挑战成功","领取纪念品"):
            acted.add("停止战斗")
            combat_start=None
        if (page=="未知" and "停止战斗" in acted and not hat_steps and
                "打开领取" not in acted and waiting_for_result<12):
            # A gap between the transient and the final victory panels never permits input.
            waiting_for_result+=1
            previous=None
            continue
        if "停止战斗" in acted and page not in ("挑战成功","领取纪念品","本性像素领取确认"):
            log("结算画面变化，已停止，请接管")
            return "待接管"
        if combat_start is not None:
            if clock()-combat_start>=plan.duration or rotation.count>=plan.attack_limit:
                log("战斗达到上限，已停止，请接管")
                return "待接管"
            if page=="未知" and clock()<animation_until:
                previous=None
                continue
            if page not in ("副本起点","副本战斗","挑战成功","领取纪念品","本性像素领取确认"):
                log("战斗画面丢失，已停止，请接管")
                return "待接管"
        if previous!=obs or page=="未知":
            sampled_offset=guide.hat_offset if page=="挑战成功" else None
            previous=obs
            continue
        if page=="本性像素领取确认":
            if preview:
                for cost in (40,80):
                    target=guide.payment_target(cost)
                    log(f"预览 · {cost} 点 · "+("按钮及费用匹配" if target else "未确认可用，请检查标红或遮挡"))
                log("当前只核对按钮外观，未确认进场余额，不点击")
                return "待接管"
            if price and not preview and witnessed_win and "打开领取" in acted:
                target=guide.payment_target(price)
                if not target:
                    log("未核实两档费用、按钮位置或可领取状态，请手动确认")
                    return "待接管"
                # Require identical observations, including the matched button,
                # across three independent captures immediately before clicking.
                for _ in range(2):
                    if guide.detect(capture())!=obs or guide.payment_target(price)!=target:
                        log("领取画面发生变化，不点击，请接管")
                        return "待接管"
                log(f"已核对硬币记 VI，尝试一次{price}点领取，不重试")
                act(target)
                if receipt:
                    receipt.attempts+=1
                    receipt.requested+=price
                    receipt.last_reward=""
                if progress:
                    progress(3,f"已点击领取 {price} 点")
                completed+=1
                result=after_payment(guide,capture,act,log,clock,plan,progress,completed,costs,receipt)
                if result=="已结束" and cooldowns:
                    cooldowns.complete("coin",log)
                if result=="已结束" and deferred:
                    return finish_activity()
                if result!="再次挑战":
                    return result
                price=costs[completed]
                log(f"第 {completed+1}/{len(costs)} 局 · 按初始预算尝试 {price} 点")
                acted={"异象界域·硬币记 VI"}
                steps=hat_steps=side_steps=0
                waiting_for_result=waiting_for_prompt=0
                sampled_offset=prior_offset=None
                combat_start=watching=None
                witnessed_start=witnessed_win=False
                previous=None
                wait.reset(3)
                payment_deadline=clock()+240
                continue
            log("领取奖励 · "+(value or "余额未知")+"，已停止，不领取、不补充")
            return "待接管"
        if price and page=="副本起点" and combat_hud(guide):
            witnessed_start=True
        if witnessed_start and (page=="挑战成功" or (page=="领取纪念品" and guide.matches("success"))):
            witnessed_win=True
        if price and not plan.combat and page in ("副本起点","副本战斗") and witnessed_start:
            if watching is None:
                watching=clock()
                log("请手动战斗。助手只观察战斗，最长 180 秒，确认挑战成功后继续。")
            if clock()-watching>=180:
                log("等待手动战斗结束超时，未领取")
                return "超时"
            wait.reset(3)
            continue
        if page in ("副本起点","副本战斗") and plan.combat:
            if preview or "异象界域·硬币记 VI" not in acted or (combat_start is None and page!="副本起点"):
                log("战斗需要本轮由助手进入硬币记 VI 并确认起点，未操作")
                return "待接管"
            if not combat_hud(guide):
                log("未确认战斗界面，已停止")
                return "待接管"
            if plan.rotation==ZHENHONG:
                if not coin_combat.active_zhenhong(guide.frame):
                    log("未确认 3 号位真红在场，已停止，不切换角色")
                    return "待接管"
                result=coin_combat.fight(act,lambda:coin_combat.end_signal(guide,capture()),
                                         clock,plan.duration,plan.attack_limit,log)
                if result!="win":
                    log({"outside":"已返回副本外","limit":"达到动作上限",
                         "timeout":"战斗超时"}[result]+"，已停止，未领取")
                    return "待接管"
                log("检测到战斗结束，停止普攻，复核结算画面")
                acted.add("停止战斗")
                previous=None
                wait.reset(3)
                continue
            if combat_start is None:
                combat_start=clock()
                rotation=Rotation(CombatScript.from_plan(plan))
                log(f"已确认副本起点 · {plan.combat_summary}，F8 停止")
            action=rotation.next_action(clock()-combat_start)
            if action is None:
                log("战斗达到上限，已停止，请接管")
                return "待接管"
            if action=="W":
                log(f"进场前进 · {rotation.walked}/{plan.walk}")
            act(action)
            # Q can hide the entire HUD. Wait without inputs until two new observations agree.
            animation_until=clock()+7 if action=="Q" else 0
            if progress and action!="W" and (rotation.count==1 or rotation.count%10==0):
                progress(3,f"{plan.rotation} · {rotation.count}/{plan.attack_limit} 次")
            previous=None
            wait.reset(3)
            continue
        if page in ("挑战成功","领取纪念品") and plan.souvenir:
            combat_start=None
            if page=="领取纪念品":
                log(("预览 · " if preview else "")+"按 F 打开领取界面"+(f"，准备核对 {price} 点费用" if price and witnessed_win else "，费用请手动确认"))
                if preview:
                    return
                act("F")
                acted.add("打开领取")
            elif not value and not hat_steps and not preview and waiting_for_result<12:
                waiting_for_result+=1
                previous=None
                continue
            elif (value or "").startswith(("左前方","右前方")) and type(guide.hat_offset) is int:
                offset=guide.hat_offset
                if (type(sampled_offset) is not int or abs(offset-sampled_offset)>40 or
                        side_steps>=4 or abs(offset)>330 or hat_steps>=6 or
                        (prior_offset is not None and (prior_offset*offset<=0 or abs(offset)>abs(prior_offset)-12))):
                    log("奖励标记未稳定靠近中心，请手动靠近魔术帽")
                    return "待接管"
                key="D" if offset>0 else "A"
                log(("预览 · " if preview else "")+f"奖励标记偏移 {offset}，短按 {key} 调整")
                if preview:
                    return "预览"
                act(key)
                side_steps+=1
                prior_offset=offset
            elif not (value or "").startswith("正前方") or hat_steps>=6:
                log("请手动靠近魔术帽，已停止移动")
                return "待接管"
            else:
                log(("预览 · " if preview else "")+"奖励标记居中，短按 W 靠近魔术帽")
                if preview:
                    return
                act("W")
                prior_offset=None
                hat_steps+=1
            previous=None
            wait.reset(3)
            continue
        if page in ("副本起点","副本战斗","挑战成功","领取纪念品"):
            log(page+" · "+(value+" · " if value else "")+"请手动操作，未发送输入")
            return "待接管"
        if "异象界域·硬币记 VI" in acted:
            continue
        if page=="异象界域·硬币记 VI":
            log("已确认硬币记 VI，普通领取 40 点，双倍领取 80 点")
            if not value:
                log("无法核对本性像素，已停止")
            elif int(value.split("/")[0])<plan.threshold:
                log("本性像素 "+value+"，不足 "+str(plan.threshold)+" 点，跳过硬币记，不补充像素")
                return skip_coin(page)
            else:
                if plan.auto_payout:
                    amount,cap=map(int,value.split("/"))
                    if not 0<=amount<=cap<=360 or not (price:=plan.price(amount)):
                        log("本性像素余额或上限异常，未进入副本")
                        return "待接管"
                if preview:
                    log("预览 · 本性像素 "+value+"，下一步进入硬币记 VI")
                    if price:
                        costs=plan.prices(amount)
                        log(f"预览 · {plan.payout_summary} · 预计 {len(costs)} 局，共 {sum(costs)} 点，未发送输入")
                    return
                if price:
                    if guide.detect(capture())!=obs:
                        log("进场余额或关卡发生变化，未进入副本")
                        return "待接管"
                    costs=plan.prices(amount)
                    payment_deadline=clock()+240
                    log(f"计划 {len(costs)} 局 · 最多 {sum(costs)} 点，预计剩余 {amount-sum(costs)} 点，预留 {plan.reserve} 点")
                log("本性像素 "+value+"，进入硬币记 VI"+("，等待确认起点" if plan.combat and plan.rewards else "，战斗需手动操作"))
                act((1640,1044))
                acted.add(page)
                previous=None
                wait.reset(2)
                continue
            return
        if "异象界域·合订本" in acted:
            continue
        if page=="异象界域·合订本":
            if not value:
                log("未能核对本性像素，停止选择副本")
                return
            if int(value.split("/")[0])<plan.threshold:
                log("本性像素 "+value+"，不足 "+str(plan.threshold)+" 点，跳过硬币记")
                return skip_coin(page)
            log(("预览 · " if preview else "")+"当前为合订本，切换至硬币记")
            if preview:
                return
            act((170,451))
            acted.add(page)
            previous=None
            wait.reset(2)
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
            wait.reset(2)
            continue
        if page=="魔术舞台传送落点":
            if plan.approach and plan.enter and steps<6:
                log(("预览 · " if preview else "")+"确认红幕与手套，短按 W 靠近舞台")
                if preview:
                    return
                act("W")
                steps+=1
                previous=None
                wait.reset(1)
                continue
            log("已识别魔术舞台落点，请沿红毯靠近幕布，等待交互提示")
            return "待接管"
        if "胡迪尼的魔术舞台" in acted:
            if page=="游戏主界面" and not (plan.approach and plan.enter):
                log("已回到场景，请确认副本入口")
                return
            continue
        if "硬币记入口" in acted and page!="胡迪尼的魔术舞台":
            continue
        if page in acted:
            continue
        if (deferred and page in ("探索指南","材料分类") and value and
                re.fullmatch(r"[0-9]{1,3}/360",value) and int(value.split("/")[0])<plan.threshold):
            log(f"本性像素 {value}，不足 {plan.threshold} 点，不补充")
            return skip_coin(page)
        if page=="胡迪尼的魔术舞台":
            if "硬币记入口" not in acted or value!="40":
                log("无法核对硬币记来源及余额，未传送")
                return
            log("已确认胡迪尼的魔术舞台，传送一次")
            act((1755,1025))
            acted.add(page)
            previous=None
            wait.reset(1)
            continue
        if not deferred and page=="每日活跃度" and plan.activity and plan.mission_points:
            obs=collect_points(guide,capture,act,log,clock,plan,obs,preview)
            if not obs:
                return "预览" if preview else "待接管"
            page,value=obs
            wait.reset(0)
        if not deferred and page=="活跃奖励候选" and plan.activity:
            index=MILESTONES.index(value[0])+1
            log(f"活跃度 100，检测到第 {index} 档奖励候选")
            if preview or not plan.claim_activity or "已尝试领取" in acted:
                log("未点击，请核对奖励。请检查自动领取设置。")
                return "待接管"
            log("尝试领取一次活跃奖励，等待五档对勾。若有弹窗请手动处理。")
            act(value)
            acted.add("等待五档对勾")
            previous=None
            wait.reset(0)
            continue
        if not deferred and page=="每日活跃度" and plan.can_defer and (partial_score(value) or 0)>0:
            deferred=True
            if receipt and not preview:
                receipt.activity_before=partial_score(value)
            log(f"{value}，按原定预算挑战硬币记，退出后复查")
        elif page=="环期每日任务" or (page=="每日活跃度" and plan.activity and not deferred):
            log(page+" · "+(value+"，" if value else "")+"请手动操作，未发送输入")
            return "待接管"
        if page=="游戏主界面":
            action="F1"
            desc="打开探索指南"
        elif (not plan.activity or deferred) and page in ("探索指南","每日活跃度","活跃奖励已领完","活跃奖励候选"):
            action=(113,649)
            desc="打开材料分类"
        elif page=="探索指南":
            action=(113,350)
            desc="核对每日活跃奖励"
        elif page=="活跃奖励已领完":
            if cooldowns and not cooldowns.cooling("activity",log):
                cooldowns.complete("activity",log)
            if "等待五档对勾" in acted:
                log("已复核五档对勾，活跃奖励领取完毕")
                acted.remove("等待五档对勾")
                acted.add("已尝试领取")
            else:
                log("今日活跃度 100，五档奖励均已领取，跳过领取")
            if not plan.travel:
                return
            action=(113,649)
            desc="打开材料分类"
        elif page=="硬币记入口":
            if not value:
                continue
            log("本性像素 "+value)
            if int(value.split("/")[0])<plan.threshold:
                log("不足 "+str(plan.threshold)+" 点，跳过硬币记，不补充像素")
                return skip_coin(page)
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
        wait.reset(1 if action in ((113,649),(340,172),(1875,665)) or not plan.activity else 0,source=obs,action=action)
    if "等待五档对勾" in acted:
        log("未复核到五档领取标记，请手动核对弹窗，未再次点击")
        return "待接管"
    log("未确认下一页，已停止。请检查当前画面和游戏权限。")
    return "超时"


def run_builtin(preview,stop,log,handle,*,images=None,shop_overlay=None,activity_only=False,plan=None,progress=None,balance=None,receipt=None,cooldowns=None):
    from runtime import bind,mss
    window=bind(stop,log,handle)
    x,y,w,h=window.rect
    with mss() as camera:
        latest=None
        def capture():
            nonlocal latest
            stop.wait(.22)
            window.guard()
            frame=np.asarray(camera.grab((x,y,x+w,y+h)))
            window.guard()
            if images is not None:
                latest=frame
                images.capture(frame)
            return frame
        def act(point):
            if images is not None and latest is not None and point not in ("普攻","E","Q","W"):
                images.capture(latest,force=True)
            window.act(point,SIZE)
        try:
            return run_route(capture,act,log,preview,shop_overlay=shop_overlay,activity_only=activity_only,plan=plan,progress=progress,balance=balance,receipt=receipt,cooldowns=cooldowns)
        finally:
            if images is not None and latest is not None:
                images.capture(latest,force=True)
