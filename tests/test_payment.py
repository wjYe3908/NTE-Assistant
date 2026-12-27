import sys,unittest
from pathlib import Path
from unittest.mock import patch
import cv2 as cv
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from plans import Plan,PAYOUTS
from builtin import Guide,run_route

ENTRY="异象界域·硬币记 VI"
START="副本起点"
WIN="挑战成功"
GIFT="领取纪念品"
CLAIM="本性像素领取确认"
LOW="本性像素不足"


class Payments(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g=Guide()

    def frame(self,red=(),offset=0):
        image=np.zeros((1152,2048,3),np.uint8)
        for key in ("confirm","consume","normal","twice","singleCost","doubleCost"):
            x,y,t=self.g.tiles[key]
            h,w=t.shape
            if key=="normal":
                x+=offset
            if key.endswith("Cost"):
                t=cv.normalize(t,None,0,255,cv.NORM_MINMAX)
            if key in red:
                image[y:y+h,x:x+w,2]=t
            else:
                image[y:y+h,x:x+w]=t[:,:,None]
        return image

    def test_vision(self):
        frame=self.frame()
        for width in (2048,1920,1600,1280):
            self.assertEqual(self.g.detect(cv.resize(frame,(width,width*9//16)))[0],CLAIM)
            for cost,x in [(40,831),(80,1345)]:
                target=self.g.payment_target(cost)
                self.assertIsNotNone(target,(width,cost))
                self.assertLess(abs(target[0]-x),3)
        self.g.detect(self.frame(red=("doubleCost",)))
        self.assertTrue(self.g.payment_target(40))
        self.assertIsNone(self.g.payment_target(80))
        for frame in (self.frame(red=("singleCost","doubleCost")),self.frame(offset=7)):
            self.g.detect(frame)
            self.assertIsNone(self.g.payment_target(40))
            self.assertIsNone(self.g.payment_target(80))

    def test_rules(self):
        self.assertEqual(Plan().price(200),0)
        for mode,expected in zip(PAYOUTS,[(0,0,0,0),(0,40,40,40),(0,0,0,80),(0,40,40,80)]):
            plan=Plan(payout=mode,souvenir=True,reserve=20)
            self.assertEqual(tuple(plan.price(v) for v in (59,60,99,100)),expected)
            self.assertEqual(plan.price(361),0)
            self.assertEqual(Plan(payout=mode).price(200),0)
        self.assertRaises(ValueError,Plan,payout="other")

    def test_preview_and_changed_balance(self):
        logs=[]
        plan=Plan(souvenir=True,payout="优先双倍")
        image=self.frame(("doubleCost",))
        run_route(lambda:image,self.fail,logs.append,True,plan=plan)
        self.assertIn("按钮及费用匹配",logs[0])
        self.assertIn("未确认可用",logs[1])
        with patch("builtin.Guide") as g:
            g.return_value.detect.side_effect=[(ENTRY,"100/360")]*2+[(ENTRY,"20/360")]
            self.assertEqual(run_route(lambda:None,self.fail,logs.append,False,plan=plan),"待接管")

    def test_route_with_templates(self):
        # Only the entry balance OCR is stubbed. Every screen and target must match.
        def scene(*names):
            frame=np.zeros((1152,2048,3),np.uint8)
            for name in names:
                x,y,t=self.g.tiles[name]
                h,w=t.shape
                frame[y:y+h,x:x+w]=t[:,:,None]
            return frame
        entry=scene("domain","coinCard","domainCost","domainEnter","coinTitle","coinSelected","levelVI")
        start=scene("arenaExit","arenaHud","arenaBonus","arenaZero")
        gift=scene("arenaExit","success","stageKey","gift")
        confirm=self.frame()
        frames=iter([entry]*3+[start]*2+[gift]*2+[confirm]*4+[scene("lowTitle","lowPixel")])
        actions=[]
        with patch.object(Guide,"read",return_value="100/360"):
            outcome=run_route(lambda:next(frames),actions.append,lambda _:None,False,
                              plan=Plan(souvenir=True,payout="优先双倍"))
        self.assertEqual(actions,[(1640,1044),"F",(1345,744)])
        self.assertEqual(outcome,"已跳过")

    def play(self,pages=(ENTRY,START,WIN,GIFT,CLAIM),funds="100/360",mode="优先双倍",
             red=(),preview=False,changed=False,combat=False,retries=0):
        actions=[]
        logs=[]
        image=self.frame(red)
        plan=Plan(reserve=20,souvenir=True,combat=combat,payout=mode,stage_retries=(0,0,0,retries))
        frames=[(p,{ENTRY:funds,WIN:"正前方",CLAIM:"领取"}.get(p)) for p in pages for _ in range(3 if p==ENTRY else 2)]
        frames.extend([frames[-1]]*500)
        iterator=iter(frames)
        actual=self.g
        def detect(_):
            state=next(iterator)
            if state[0]==CLAIM:
                actual.detect(image)
            return state
        with patch("builtin.Guide") as mock:
            g=mock.return_value
            g.matches.side_effect=lambda *names:names!=("success",)
            g.detect.side_effect=detect
            if changed:
                g.payment_target.side_effect=[(831,746),(831,746),None]
            else:
                g.payment_target.side_effect=actual.payment_target
            status=run_route(lambda:None,actions.append,logs.append,preview,
                             iter(i*.1 for i in range(3000)).__next__,plan=plan)
        return actions,logs,status

    def test_late_result_does_not_repeat_payment(self):
        actions,logs,status=self.play(retries=2)
        self.assertEqual(actions,[(1640,1044),"W","F",(1345,744)])
        self.assertEqual(len([l for l in logs if "重新核对" in l]),2)
        self.assertEqual(status,"待接管")

    def test_price_and_no_retries(self):
        for amount,button in ((60,(831,746)),(99,(831,746)),(100,(1345,744))):
            actions,logs,status=self.play(funds=f"{amount}/360")
            self.assertEqual(actions,[(1640,1044),"W","F",button])
            self.assertEqual(status,"待接管")
            self.assertIn("未核实到账",logs[-1])
        self.assertEqual(self.play(combat=True)[0],[(1640,1044),"W","W","F",(1345,744)])
        self.assertEqual(self.play(mode="双倍 80",funds="99/360")[0],[])
        self.assertEqual(self.play(funds="399/360")[0],[])
        self.assertEqual(self.play(funds="80/999")[0],[])
        self.assertEqual(self.play(preview=True)[0],[])

    def test_evidence_required(self):
        for pages in ((ENTRY,WIN,GIFT,CLAIM),(ENTRY,START,GIFT,CLAIM),(ENTRY,START,WIN,CLAIM),
                      (CLAIM,),(WIN,GIFT,CLAIM),(ENTRY,START,WIN,GIFT,LOW)):
            actions=self.play(pages)[0]
            self.assertFalse(any(isinstance(a,tuple) and a[1]<800 for a in actions))
        for options in (dict(changed=True),dict(red=("doubleCost",)),dict(mode="手动确认")):
            self.assertLessEqual(len(self.play(**options)[0]),3)
