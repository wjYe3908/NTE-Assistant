"""Generated lettered controls, with no captured account data."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch,Mock
import cv2 as cv
import numpy as np
from PIL import Image,ImageDraw,ImageFont

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from plans import Plan
from builtin import Guide,after_payment,run_route
from settlement import result_panel,exit_target,ResultPanel,RunReceipt


def controls(left="退出挑战",right="再次挑战",dialog=False):
    img=Image.new("RGB",(2048,1152),"#181820")
    draw=ImageDraw.Draw(img)
    font=ImageFont.truetype("msyhbd.ttc",31)
    y=746 if dialog else 995
    for x,word,color in [(740,left,"#eeeeee"),(1230,right,"#f44387")]:
        draw.rounded_rectangle((x-175,y-34,x+175,y+34),34,fill=color)
        draw.text((x,y),word,font=font,fill="#1a1718",anchor="mm")
    return cv.cvtColor(np.asarray(img),cv.COLOR_RGB2BGR)


class SettlementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g=Guide()
        cls.frame=controls()

    def test_labels(self):
        for width in (2048,1920,1280):
            image=cv.resize(cv.resize(self.frame,(width,width*9//16)),(2048,1152))
            panel=result_panel(image,self.g.rec)
            self.assertTrue(ResultPanel((740,995),(1230,995)).agrees(panel),(width,panel))
        self.assertIsNotNone(exit_target(controls("取消","确定",True),self.g.rec))
        self.assertIsNone(exit_target(controls("取消","购买",True),self.g.rec))
        for left,right in [("再次挑战","退出挑战"),("退出挑战","领取奖励"),("退出挑战","")]:
            self.assertIsNone(result_panel(controls(left,right),self.g.rec))

    def test_countdown(self):
        for label,valid in [("退出(288s)",True),("退出(1s)",True),("退出(300s)",True),
                            ("退出(301s)",False),("退出(1s)购买",False),("再次挑战(30s)",False)]:
            labels=[(label,(778,994),294,62),("再次挑战",(1268,994),293,62)]
            with patch("settlement.buttons",return_value=labels):
                self.assertEqual(bool(result_panel(self.frame,self.g.rec)),valid)

    def test_result_amount(self):
        from settlement import reward_text
        guide=Mock()
        guide.read.side_effect=["获得道具","120000","287/360"]
        text=reward_text(guide)
        self.assertIn("120,000",text)
        self.assertIn("287/360",RunReceipt(1,40,last_reward=text).summary())
        guide.read.side_effect=["获得道具","120000","387/360"]
        self.assertFalse(reward_text(guide))

    def test_limit(self):
        for bad in [0,10,1.0,True]:
            self.assertRaises(ValueError,Plan,rounds=bad)
        self.assertRaises(ValueError,Plan,leave=1)
        self.assertEqual(Plan(rounds=3).prices(320),())
        self.assertEqual(Plan(payout="普通 40",souvenir=True,rounds=3).prices(320),(40,40,40))
        self.assertEqual(Plan(payout="优先双倍",souvenir=True,rounds=5,reserve=30).prices(236),(80,80,40))
        self.assertEqual(Plan(payout="双倍 80",souvenir=True,rounds=5,reserve=30).prices(236),(80,80))

    def test_read_only(self):
        logs=[]
        self.assertEqual(run_route(lambda:self.frame,self.fail,logs.append,True),"预览")
        self.assertIn("未点击",logs[-1])

    def watch(self,states,costs=(40,),leave=True):
        pages=iter(states+["未知"]*500)
        actions=[]
        plan=Plan(payout="普通 40",souvenir=True,rounds=len(costs),leave=leave)
        def detect(_):
            page=next(pages)
            self.g.frame=self.frame if page=="结算" else dialog if page=="异象空间退出确认" else None
            return page,None
        dialog=controls("取消","确定",True)
        with patch.object(self.g,"detect",side_effect=detect),patch.object(self.g,"matches",return_value=True):
            result=after_payment(self.g,lambda:None,actions.append,lambda _:None,iter(i*.1 for i in range(1000)).__next__,plan,None,1,costs)
        return result,actions

    def test_world(self):
        result,actions=self.watch(["结算"]*3+["异象空间退出确认"]*4+["游戏主界面"]*2)
        self.assertEqual(result,"已结束")
        self.assertEqual(len(actions),2)
        self.assertLess(actions[0][0],1000)
        self.assertGreater(actions[1][0],1050)

    def test_guards(self):
        for states in (["结算"]*2,["结算","结算","未知","结算"],["游戏主界面"]*5):
            self.assertEqual(self.watch(states),("待接管",[]))
        self.assertEqual(self.watch(["结算"]*3,leave=False),("待接管",[]))
        result,actions=self.watch(["结算"]*4+["本性像素领取确认"],(40,40))
        self.assertEqual(result,"待接管")
        self.assertEqual(len(actions),1)
        self.assertGreater(actions[0][0],1050)

    def test_two_rounds_budget_and_new_start(self):
        self.check_two_rounds(False)

    def test_rotation_resets_on_new_start(self):
        self.check_two_rounds(True)

    def check_two_rounds(self,combat):
        entry="异象界域·硬币记 VI"
        start="副本起点"
        gift="领取纪念品"
        claim="本性像素领取确认"
        world="魔术舞台传送落点"
        end=[gift]*2+[claim]*4+["结算"]*3
        pages=iter([entry]*3+[start]*2+end+["未知"]+[start]*4+end+[world]*2)
        actions=[]
        logs=[]
        plan=Plan(souvenir=True,payout="优先双倍",reserve=40,rounds=5,leave=True,
                  combat=combat,walk=0,rotation="自定义",combo=("E","Q"),e_interval=90)
        receipt=RunReceipt()
        def capture():
            page=next(pages)
            self.g.frame=self.frame if page=="结算" else None
            return page,"160/360" if page==entry else None
        with patch("builtin.Guide",return_value=self.g),patch.object(self.g,"detect",side_effect=lambda image:image),\
             patch.object(self.g,"matches",return_value=True),patch.object(self.g,"payment_target",side_effect=lambda price:(price,740)):
            cooldowns=Mock()
            cooldowns.prepare.return_value=plan
            outcome=run_route(capture,actions.append,logs.append,False,plan=plan,receipt=receipt,cooldowns=cooldowns)
        cooldowns.complete.assert_called_once_with("coin",logs.append)
        self.assertEqual(receipt,RunReceipt(2,120,2,True))
        self.assertIn("到账未核实",receipt.summary())
        self.assertEqual(outcome,"已结束")
        opening=["E"] if combat else []
        self.assertEqual(actions,[(1640,1044),*opening,"F",(80,740),(1230,995),*opening,"F",(40,740),(740,995)])
        self.assertIn("2 次结算",logs[-1])

    def test_deferred_round(self):
        partial=("每日活跃度","活跃度 40/100 · 已确认 1/5 档对勾")
        entry=("异象界域·硬币记 VI","40/360")
        world=("魔术舞台交互",None)
        observations=iter([partial]*2+[entry]*3+[("副本起点",None)]*2+
            [("领取纪念品",None)]*2+[("本性像素领取确认",None)]*4+[("结算",None)]*3+
            [world]*4+[("硬币记入口","0/360")]*2+[("活跃奖励候选",(1755,258))]*2+
            [("活跃奖励已领完","100/100")]*2)
        def capture():
            obs=next(observations)
            self.g.frame=self.frame if obs[0]=="结算" else None
            return obs
        plan=Plan(souvenir=True,payout="普通 40",leave=True,defer_activity=True,claim_activity=True)
        receipt=RunReceipt()
        actions=[]
        with patch("builtin.Guide",return_value=self.g),patch.object(self.g,"detect",side_effect=lambda image:image),patch.object(self.g,"matches",return_value=True),patch.object(self.g,"payment_target",return_value=(40,740)):
            outcome=run_route(capture,actions.append,lambda _:None,False,plan=plan,receipt=receipt)
        self.assertEqual(outcome,"已结束")
        self.assertEqual(actions,[(113,649),(1640,1044),"F",(40,740),(740,995),"F1",(113,350),(1755,258)])
        self.assertIn("40 → 100",receipt.summary())
