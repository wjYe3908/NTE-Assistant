import unittest,sys
from unittest.mock import patch
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import cv2 as cv
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from activity import mission_button
from builtin import Guide,run_route,recheck_activity
from plans import Plan,solo_plan


def sample(words=("领取",),colour="#ff5596"):
    img=Image.new("RGB",(2048,1152),"#202026")
    draw=ImageDraw.Draw(img)
    for index,word in enumerate(words):
        x=510+300*index
        draw.rounded_rectangle((x-127,854,x+127,910),28,fill="#593747",outline=colour,width=5)
        draw.text((x,882),word,fill="#ffffff",font=ImageFont.truetype("msyhbd.ttc",26),anchor="mm")
    return cv.cvtColor(np.array(img),cv.COLOR_RGB2BGR)


class ActivityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g=Guide()

    def test_labels(self):
        for word in ("领取","一键领取","前往","购买","领取奖励","确定"):
            with self.subTest(word=word):
                found,target=mission_button(sample([word]),self.g.rec)
                self.assertTrue(found)
                self.assertEqual(target,(510,882) if word in ("领取","一键领取") else None)
        self.assertEqual(mission_button(sample(("领取","领取")),self.g.rec),(True,None))
        self.assertEqual(mission_button(sample(colour="#ababab"),self.g.rec),(False,None))

    def test_hovered_navigation(self):
        img=Image.new("RGB",(2048,1152),"#202026")
        draw=ImageDraw.Draw(img)
        draw.rounded_rectangle((378,848,598,918),35,fill="#eeeeee",outline="#ff5596",width=4)
        draw.text((488,883),"前往",fill="#232323",font=ImageFont.truetype("msyhbd.ttc",26),anchor="mm")
        frame=cv.cvtColor(np.array(img),cv.COLOR_RGB2BGR)
        self.assertEqual(mission_button(frame,self.g.rec),(False,None))

    def test_live_login_button(self):
        frame=sample()
        frame[frame.min(axis=2)>183]=(150,85,255)
        frame=np.roll(frame,(2,-23),axis=(0,1))
        def response(word,score):
            return [(word,score)]*2,None
        from unittest.mock import Mock
        for title,count,expected in (("登录游戏 ","1/1",(487,884)),("「一咖舍」收取1次方斯","1/1",(487,884)),("登录游戏","1/1",(487,884)),("登录游戏","0/1",None),("其他","1/1",None)):
            rec=Mock(side_effect=[response("领取",.52),response(count,.67),response(title,.76)])
            self.assertEqual(mission_button(frame,rec),(True,expected))

    def test_multiple_completed_cards(self):
        from unittest.mock import Mock
        frame=sample(())
        tile=cv.resize(sample()[848:916,375:645],(220,68))
        tile[tile.min(axis=2)>183]=(150,85,255)
        for x in (488,824):
            frame[850:918,x-110:x+110]=tile
        def pair(word):
            return [(word,.85)]*2,None
        for last,target in (("1/1",(488,884)),("0/1",None)):
            rec=Mock(side_effect=[pair("领取"),pair("1/1"),pair("领取"),pair(last)])
            self.assertEqual(mission_button(frame,rec),(True,target))

    def execute(self,states,preview=False,after=False):
        plan=solo_plan("activity",{"mission_points":True,"claim_activity":True})
        states=iter(states)
        actions=[]
        logs=[]
        def detect(_):
            score,frame=next(states)
            self.g.frame=frame
            if score==100:
                return "活跃奖励已领完","100/100"
            if score==101:
                return "活跃奖励候选",(1755,258)
            return "每日活跃度",f"活跃度 {score}/100 · 已确认 0/5 档对勾"
        clock=iter(range(100)).__next__
        with patch("builtin.Guide",return_value=self.g),patch.object(self.g,"detect",side_effect=detect):
            if after:
                result=recheck_activity(self.g,lambda:None,actions.append,logs.append,clock,plan,None,None)
            else:
                result=run_route(lambda:None,actions.append,logs.append,preview,clock,plan=plan)
        return actions,result,logs

    def test_points_then_rewards(self):
        f=sample()
        for after in (False,True):
            actions,result,logs=self.execute([(0,f)]*4+[(20,f)]*4+[(101,f)]*2+[(100,f)]*2,after=after)
            self.assertEqual(actions,[(510,882),(510,882),(1755,258)])
            self.assertIn("任务积分复核 · 0 → 20",logs)

    def test_preview_and_disappearance(self):
        f=sample()
        self.assertEqual(self.execute([(20,f)]*4,True)[0],[])
        self.assertEqual(self.execute([(20,f)]*3+[(20,sample(()))])[0],[])

    def test_stale_score_no_repeat(self):
        actions,result,logs=self.execute([(20,sample())]*30)
        self.assertEqual(actions,[(510,882)])
        self.assertEqual(result,"待接管")

    def test_ambiguous_and_missing(self):
        for f in (sample(("领取","领取")),sample(["前往"]),sample(())):
            actions,result,_=self.execute([(20,f)]*2)
            self.assertEqual(actions,[])
            self.assertEqual(result,"待接管")

    def test_disabled_or_zero_never_starts_dungeon(self):
        for score in (0,20):
            plan=Plan(souvenir=True,payout="普通 40",leave=True,defer_activity=score==0)
            with patch("builtin.Guide") as g,patch("builtin.mission_button") as button:
                g.return_value.detect.return_value=("每日活跃度",f"活跃度 {score}/100 · 已确认 0/5 档对勾")
                self.assertEqual(run_route(lambda:None,self.fail,lambda _:None,False,plan=plan),"待接管")
                button.assert_not_called()

    def test_missing_button_after_increase(self):
        f=sample()
        actions,result,logs=self.execute([(20,f)]*4+[(40,sample(()))]*2)
        self.assertEqual(actions,[(510,882)])
        self.assertEqual(result,"待接管")
        self.assertIn("任务积分复核 · 20 → 40",logs)
