"""店长特供 3-10。只分析图像并返回动作，不负责键鼠。"""
from pathlib import Path
import re
import cv2 as cv
import numpy as np
import rapidocr_onnxruntime as ocr
from rapidocr_onnxruntime.ch_ppocr_v3_rec.text_recognize import TextRecognizer

# 录屏原始客户区坐标
ANCHORS = dict(entry=(1470,708), counter=(1534,708), level=(510,179), start=(2140,1310),
               energy=(2010,28), hammer=(57,530), goal=(2040,55),
               win=(1080,226), claim=(1450,1090), cost=(1460,1180), stage=(1120,432))
SIZE = (2558,1438)


def has_order(small):
    # 顾客头顶订单的金色外圈，三条座位通道均在该区域内。
    roi = small[64:250,365:915]
    gold = cv.inRange(cv.cvtColor(roi,cv.COLOR_BGR2HSV),(12,130,155),(37,255,255))
    gold = cv.morphologyEx(gold,cv.MORPH_CLOSE,cv.getStructuringElement(cv.MORPH_ELLIPSE,(5,5)))
    for contour in cv.findContours(gold,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)[0]:
        x,y,w,h = cv.boundingRect(contour)
        if 43<=w<=68 and 32<=h<=69 and abs(w-h)<20:
            return True
    return False


class Vision:
    def __init__(self):
        root = Path(__file__).with_name("assets")
        self.templates = {k: cv.imdecode(np.frombuffer((root / (k+".png")).read_bytes(),
                                                      dtype=np.uint8), cv.IMREAD_GRAYSCALE)
                          for k in ANCHORS}
        if any(t is None for t in self.templates.values()):
            raise RuntimeError("缺少识别模板，请检查 assets")
        model = Path(ocr.__file__).parent/"models"/"ch_PP-OCRv3_rec_infer.onnx"
        self.rec = TextRecognizer(dict(model_path=str(model),use_cuda=False,
                                       rec_batch_num=6,rec_img_shape=[3,48,320]))

    def inspect(self, img):
        small = cv.resize(img, (1279,719), interpolation=cv.INTER_AREA)
        gray = cv.cvtColor(small, cv.COLOR_BGR2GRAY)
        result = {}
        for name, (x,y) in ANCHORS.items():
            t = self.templates[name]
            h,w = t.shape
            x,y = x//2,y//2
            pad = 24 if name=="hammer" else 7
            roi = gray[y-pad:y+h+pad,x-pad:x+w+pad]
            _,score,_,(dx,dy)=cv.minMaxLoc(cv.matchTemplate(roi,t,cv.TM_CCOEFF_NORMED))
            result[name] = score
            if name=="hammer":
                point=(117+2*(dx-pad),605+2*(dy-pad))
        return result,point,small

    def scores(self,img):
        return self.inspect(img)[0]

    def number(self, img, fee=False):
        x,y,r,b = (1597,1177,1674,1216) if fee else (2100,43,2290,86)
        h,w = img.shape[:2]
        votes=[]
        for dx in ((-1,0,1) if fee else (0,)):
            a = img[round(y*h/1438):round(b*h/1438), round(x*w/2558)+dx:round(r*w/2558)+dx]
            a = cv.resize(a,(r-x,b-y),interpolation=cv.INTER_CUBIC)
            readings,_ = self.rec([a,255-a])
            (value,score),(other,score2) = readings
            if value == other and min(score,score2) >= (0.60 if fee else 0.72):
                votes.append(value)
        if len(votes)<(2 if fee else 1) or len(set(votes))!=1:
            return None
        value=votes[0]
        if re.fullmatch(r"[1-9][0-9]?",value) and fee:
            return int(value)
        if not fee and re.fullmatch(r"[0-9]{1,3}/700", value):
            n = int(value.split("/")[0])
            if n <= 700:
                return n

    def scene(self, img):
        s,point,small = self.inspect(img)
        if min(s["level"],s["start"],s["energy"]) > .76:
            return "关卡", self.number(img)
        if min(s["win"],s["claim"],s["cost"],s["stage"],s["energy"]) > .74:
            fee = self.number(img,True)
            balance = self.number(img)
            if fee is not None and balance is not None:
                return "结算", (fee,balance)
            return "结算", None
        if s["hammer"] > .68 and s["goal"] > .75:
            if not has_order(small):
                return "营业", None
            # 比较右侧连击数字的白色笔画，避免连续来客时误判为一直没响应。
            digits = cv.cvtColor(small[274:311,1209:1268],cv.COLOR_BGR2GRAY)
            signature = int.from_bytes(np.packbits(cv.resize(digits,(30,18))>200).tobytes(),"big")
            return "营业", (point,signature)
        if s["entry"] > .84 or s["counter"] > .84:
            return "柜台", None
        return "未知", None


class CoffeeTask:
    def __init__(self, rounds, reserve, limit, log):
        self.rounds, self.reserve, self.limit, self.log = rounds,reserve,limit,log
        self.phase = "准备"
        self.last = None
        self.since = 0
        self.count = self.spent = 0
        self.done = False
        self.result_at = None
        self.hammer_only = False
        self.reset_hammer()

    def reset_hammer(self):
        self.hits = 0
        self.next_hit = 0
        self.pending_since = None
        self.combo = None
        self.last_order = None
        self.reported_idle = False

    def finish(self, reason):
        self.done = True
        self.log(f"{reason}。已核实 {self.count} 局，共消耗 {self.spent} 活力")

    def change(self, phase, now):
        self.phase, self.since, self.last = phase,now,None
        self.log(phase)

    def step(self, observation, now):
        if self.done:
            return
        timeout = {"准备":12,"等待关卡":16,"等待营业":30,"营业中":155,"复查余额":18}
        if now-self.since > timeout[self.phase]:
            return self.finish(self.phase+"超时，请检查游戏画面")
        scene,n = observation
        if scene != "结算":
            self.result_at = None
        elif self.result_at is None:
            self.result_at = now
        previous_scene = self.last[0] if self.last else None
        stable = observation == self.last
        self.last = observation
        if scene == "未知":
            return
        if scene == "营业" and self.phase in ("准备","等待营业","营业中"):
            if self.phase == "准备":
                if previous_scene != "营业":
                    return
                self.hammer_only = True
                self.log("接管营业 · 只点锤子，结算时停止")
            if self.phase != "营业中":
                self.reset_hammer()
                self.change("营业中",now)
            if n is None:
                self.pending_since = None
                if not self.reported_idle and now-(self.last_order or self.since)>8:
                    self.log("暂未识别到订单，等待顾客")
                    self.reported_idle=True
                return
            self.reported_idle=False
            self.last_order=now
            point,signature=n
            if self.pending_since is None or (signature ^ self.combo).bit_count()>14:
                self.pending_since=now
                self.combo=signature
            if now-self.pending_since>6:
                return self.finish("订单持续未消失，请检查锤子点击和游戏权限")
            if now<self.next_hit:
                return
            self.next_hit=now+.32
            self.hits+=1
            if self.hits==1 or self.hits%10==0:
                self.log(f"识别到订单 · 第 {self.hits} 次点击锤子")
            return point
        if not stable:
            return
        if self.hammer_only:
            if scene in ("结算","关卡"):
                self.finish("已结束锤子接管，未自动领取")
            return
        if scene == "柜台" and self.phase == "准备":
            self.change("等待关卡",now)
            return "F"
        if n is None:
            return
        if scene == "关卡":
            if self.phase == "复查余额":
                if now-self.since < 1.5:
                    return
                if self.balance-n != self.fee:
                    return self.finish(f"领取后余额异常，原有 {self.balance}，现有 {n}，请人工核对")
                self.spent += self.fee
                self.count += 1
                self.log(f"第 {self.count} 局已核实，剩余 {n}")
                if self.count >= self.rounds:
                    return self.finish("达到局数")
            elif self.phase not in ("准备","等待关卡"):
                return
            if n <= self.reserve:
                return self.finish(f"当前活力 {n} 已达保留线")
            self.balance = n
            self.log(f"当前活力 {n}，开始第 {self.count+1} 局")
            self.change("等待营业",now)
            return (2290,1340)
        if scene == "结算" and self.phase == "营业中":
            if now-self.result_at < 1.1:
                return
            n,balance = n
            if balance != self.balance:
                return self.finish(f"结算活力 {balance} 与开局 {self.balance} 不一致，未领取")
            if n > self.limit or self.balance-n < self.reserve:
                return self.finish(f"本局需 {n} 活力，超过限制，未领取")
            self.fee = n
            self.log(f"领取奖励，预计消耗 {n}")
            self.change("复查余额",now)
            return (1546,1136)

