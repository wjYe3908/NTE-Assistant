import sys, unittest
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from builtin import run_route
from plans import DAILY_CHAIN,Preferences,ZHENHONG
from settlement import ResultPanel,RunReceipt

WORLD=("游戏主界面",None)
DOOR=("魔术舞台交互",None)
ENTRY=("异象界域·硬币记 VI","210/360")
START=("副本起点","0/4")
DONE=("活跃奖励已领完","100/100")
CANDIDATE=("活跃奖励候选",(1755,258))
POINTS=("每日活跃度","活跃度 80/100 · 已确认 2/5 档对勾")


class DailyChainTests(unittest.TestCase):
    def test_defaults(self):
        with TemporaryDirectory() as folder:
            prefs=Preferences(Path(folder))
            self.assertEqual(prefs.plan,DAILY_CHAIN)
            self.assertEqual(prefs.plan.rotation,ZHENHONG)
            self.assertEqual(prefs.plan.enabled(),["travel","enter","rewards","activity"])
            self.assertEqual(prefs.plan.starting_at("activity").enabled(),["activity"])
            self.assertEqual(prefs.plan.starting_at("enter").enabled(),["enter","rewards","activity"])
            for amount in range(361):
                self.assertEqual(prefs.plan.prices(amount),(40,)*(amount//40))
            prefs.save()
            self.assertEqual(Preferences(Path(folder)).plan,DAILY_CHAIN)

    def replay(self,frames,preview=False):
        actions=[]
        receipt=RunReceipt()
        with patch("builtin.Guide") as factory,patch("builtin.coin_combat.active_zhenhong",return_value=True),patch(
             "builtin.coin_combat.end_signal",return_value="win"),patch("builtin.result_panel",return_value=ResultPanel((778,994),(1268,994))),patch(
             "builtin.reward_text",return_value=""),patch("builtin.mission_button",return_value=(True,(1400,600))):
            g=factory.return_value
            g.matches.return_value=True
            g.payment_target.return_value=(831,746)
            g.detect.side_effect=frames
            result=run_route(lambda:None,actions.append,lambda _:None,preview,
                             iter(i/10 for i in range(4000)).__next__,plan=DAILY_CHAIN,receipt=receipt)
        return result,actions,receipt

    def test_five_then_points_then_rewards(self):
        frames=[WORLD]*2+[CANDIDATE]*2+[("材料分类","210/360")]*2+[("硬币记入口","210/360")]*2
        frames+=[("胡迪尼的魔术舞台","40")]*2+[DOOR]*2+[ENTRY]*3
        for n in range(5):
            frames+=[START]*(4 if n else 2)+[("领取纪念品",None)]*2+[("本性像素领取确认",None)]*4+[("结算",None)]*3
        frames+=[WORLD]*4+[("硬币记入口","10/360")]*2+[POINTS]*4+[CANDIDATE]*2+[DONE]*2
        result,a,r=self.replay(frames)
        self.assertEqual(result,"已结束")
        self.assertEqual((r.attempts,r.requested,r.panels,r.returned),(5,200,5,True))
        self.assertEqual(a.count("W3"),5)
        self.assertEqual(a.count((1268,994)),4)
        self.assertEqual(a.count((831,746)),5)
        self.assertEqual(a.count(CANDIDATE[1]),1)
        self.assertEqual(a[-5:],[(778,994),"F1",(113,350),(1400,600),CANDIDATE[1]])

    def test_low_and_already_claimed(self):
        low=("硬币记入口","10/360")
        result,a,r=self.replay([low]*4+[DONE]*2)
        self.assertEqual((result,a,r.attempts),("已结束",[(113,350)],0))
        self.assertEqual(self.replay([low]*2,True)[:2],("预览",[]))
        result,a,r=self.replay([DOOR]*2+[("异象界域·合订本","39/360")]*2+[WORLD]*2+[CANDIDATE]*2+[DONE]*2)
        self.assertEqual((result,a,r.attempts),("已结束",["F","ESC","F1",CANDIDATE[1]],0))
