"""Optional 一咖舍 income pass. Positions in normalized 2048 x 1152 pixels."""
from pathlib import Path
import cv2 as cv
import re
from page_wait import PageWait
import rapidocr_onnxruntime as ocr
from rapidocr_onnxruntime.ch_ppocr_v3_det import TextDetector


def detector():
    path=Path(ocr.__file__).parent/"models"/"ch_PP-OCRv3_det_infer.onnx"
    return TextDetector(dict(model_path=str(path),use_cuda=False,limit_side_len=960,
        limit_type="min",thresh=.3,box_thresh=.5,max_candidates=1000,unclip_ratio=1.6,
        use_dilation=True,score_mode="fast"))


def city_sign(frame,recognize):
    """Confirm the tilted cafe sign on the default city map, before full OCR."""
    if getattr(frame,"shape",())!=(1152,2048,3):
        return False
    def matches(tile,word,limit):
        pair=recognize([tile,255-tile])[0]
        return len(pair)==2 and all(text==word and score>=limit for text,score in pair)
    if not matches(frame[40:90,118:261],"都市大亨",.66):
        return False
    if not matches(frame[405:467,1570:1652],"车库",.59):
        return False
    sign=frame[585:785,525:825]
    tile=cv.warpAffine(sign,cv.getRotationMatrix2D((150,100),-16,1),(300,200))[68:133,71:231]
    return matches(tile,"一咖舍",.64)


def shop_screen(frame,recognize):
    if getattr(frame,"shape",())!=(1152,2048,3):
        return None
    # The active shop page has a light employee pane. Reject dimmed dialogs.
    if frame[120:155,810:1380].mean()<145:
        return None
    for tile,word in ((frame[32:73,116:241],"商铺管理"),(frame[230:281,151:281],"一咖舍"),
                      (frame[788:831,327:435],"累计营收")):
        readings=recognize([tile,255-tile])[0]
        if len(readings)!=2 or any(s!=word or p<.65 for s,p in readings):
            return None
    button=frame[979:1020,314:444]
    pair=recognize([button,255-button])[0]
    active=button.mean()>100 and len(pair)==2 and all(s=="提取收益" and p>.64 for s,p in pair)
    return ("一咖舍",(380,999) if active else None)


def report_screen(frame,recognize):
    """Never treat an unrelated pink confirmation button as the shop report."""
    if getattr(frame,"shape",())!=(1152,2048,3):
        return None
    for tile,word,limit in ((frame[155:218,914:1134],"营收报告",.70),
                            (frame[449:486,968:1077],"收入明细",.69),
                            (frame[670:709,944:1100],"店内总营收额",.75),
                            (frame[958:997,990:1059],"确定",.50)):
        pair=recognize([tile,255-tile])[0]
        if len(pair)!=2 or any(s!=word or p<limit for s,p in pair):
            return None
    total=frame[750:835,1102:1296]
    pair=recognize([total,255-total])[0]
    if (len(pair)==2 and pair[0][0]==pair[1][0] and min(p for _,p in pair)>.72
            and re.fullmatch(r"[1-9][0-9]{0,2}(?:,[0-9]{3}){0,2}",pair[0][0])):
        return pair[0][0]
    return "未读清"


def close_report_hint(frame,recognize):
    if getattr(frame,"shape",())!=(1152,2048,3):
        return False
    tile=frame[995:1046,891:1157]
    pair=recognize([tile,255-tile])[0]
    return len(pair)==2 and all(s.strip()=="点击空白区域关闭" and p>.76 for s,p in pair)


class IncomeReader:
    def __init__(self,rec):
        self.rec=rec
        self.detect=detector()

    def read(self,frame):
        boxes,_=self.detect(frame)
        coords=[]
        crops=[]
        if boxes is None or len(boxes)>130:
            return []
        for box in boxes:
            x,y,w,h=cv.boundingRect(box)
            if not (15<=h<=96 and 1.05*h<=w<=min(14*h,480)):
                continue
            tile=frame[y:y+h,x:x+w]
            coords.append((x+w//2,y+h//2))
            crops.extend([tile,255-tile])
        if not crops:
            return []
        readings,_=self.rec(crops)
        words=[]
        for (x,y),(a,p),(b,q) in zip(coords,readings[::2],readings[1::2]):
            if a==b and min(p,q)>(.58 if len(a)==2 else .65):
                words.append(("".join(a.split()),x,y))
        return words


def classify(words):
    def find(labels,area=(0,0,2048,1152)):
        l,t,r,b=area
        return [(x,y) for text,x,y in words if text in labels and l<x<r and t<y<b]
    if any(k in text for text,_,_ in words for k in
           ("确认购买","是否购买","确认补货","商品列表","确认消耗","支付","送货上门","确认花费")):
        return "操作确认",None
    if find(("点击空白区域关闭",)):
        return "关闭提示",None
    report=find(("营收报告","收入明细","店内总营收额"))
    if report:
        buttons=find(("确定",),(400,540,1648,1115))
        return "营收报告",buttons[0] if len(buttons)==1 else None
    shops=find(("一咖舍",))
    left=(40,92,738,1060)
    collect=find(("提取收益",),left)
    if shops and (collect or find(("补货","累计营收","累计营业时间","商品"),left)):
        return "一咖舍",collect[0] if len(collect)==1 else None
    if find(("都市大亨","大亨等级","都市闲趣","CITYTYCOON")):
        if len(shops)==1:
            x,y=shops[0]
            if 220<x<1860 and 100<y<884:
                return "都市大亨",(x,y+144)
        return "都市大亨",None
    return "未知",None


def agrees(a,b):
    if not a or a[0]!=b[0]:
        return False
    if not a[1] or not b[1]:
        return a==b
    return all(abs(i-j)<=4 for i,j in zip(a[1],b[1]))


def collect_income(guide,capture,act,log,preview,clock,plan,progress=None):
    reader=None
    state="开始"
    dismissed=False
    previous=None
    stable=0
    last_total=None
    wait=PageWait(plan,clock,log,0)
    while wait.active():
        if wait.fresh:
            previous=None
            stable=0
        page,_=guide.detect(capture())
        if page in ("游戏主界面","魔术舞台交互","魔术舞台传送落点"):
            obs=("大世界",None)
        elif page=="未知" and state=="已确认" and not dismissed and close_report_hint(guide.frame,guide.rec):
            obs=("关闭提示",None)
        elif page=="未知" and state=="等报告" and (total:=report_screen(guide.frame,guide.rec)):
            if total!=last_total:
                stable=0
            last_total=total
            obs=("营收报告",(1024,978))
        elif page=="未知" and state in ("开始","找店","离店","已确认","店内","返回") and city_sign(guide.frame,guide.rec):
            obs=("都市大亨",(675,687))
        elif page=="未知" and state in ("开始","店内","已确认","找店") and (
                shop:=shop_screen(guide.frame,guide.rec)):
            obs=shop
        elif page=="未知":
            if reader is None:
                reader=IncomeReader(guide.rec)
            obs=classify(reader.read(guide.frame))
        else:
            log(f"一咖舍 · 当前为{page}，请从大世界或店铺页开始")
            return "待接管"
        stable=stable+1 if agrees(previous,obs) else 1
        previous=obs
        page,target=obs
        if page=="操作确认":
            log("一咖舍 · 发现商品或支付提示，停止操作")
            return "待接管"
        if stable<3 or page=="未知":
            continue
        if state in ("离店","返回") and page=="大世界":
            log("一咖舍 · 已确认营收报告并返回大世界，金额未核实")
            return "已结束"
        if state=="开始" and page=="大世界":
            action,description,next_state="F5","打开都市大亨","找店"
        elif state in ("开始","找店") and page=="都市大亨" and target:
            action,description,next_state=target,"进入一咖舍","店内"
        elif state in ("开始","找店","店内") and page=="一咖舍" and target:
            action,description,next_state=target,"提取收益","等报告"
        elif state=="等报告" and page=="营收报告" and target:
            if last_total and target==(1024,978):
                log("一咖舍 · 报告显示店内总营收额 "+last_total)
            action,description,next_state=target,"确认营收报告","已确认"
        elif state=="已确认" and page=="关闭提示" and not dismissed:
            dismissed=True
            action,description,next_state="ESC","关闭报告提示","已确认"
        elif state=="已确认" and page=="一咖舍":
            action,description,next_state="ESC","离开一咖舍","离店"
        elif state in ("离店","已确认") and page=="都市大亨":
            action,description,next_state="ESC","退出都市大亨","返回"
        elif state=="已确认" and page=="大世界":
            log("一咖舍 · 已返回大世界，金额未核实")
            return "已结束"
        else:
            if preview:
                log(f"预览 · {page}，未确认可操作目标")
                return "预览"
            continue
        log(("预览 · " if preview else "")+"一咖舍 · "+description)
        if preview:
            return "预览"
        if progress:
            progress(0,"一咖舍 · "+description)
        act(action)
        previous=None
        state=next_state
        wait.reset(0)
    log(f"一咖舍 · {state}阶段超时，未确认下一页，请手动核对。不会重复提取。")
    return "待接管"
