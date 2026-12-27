import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from builtin import run_route
from plans import Preferences, SOLO_FIELDS, solo_plan


class SoloTests(unittest.TestCase):
    def test_stage_isolation(self):
        for key in SOLO_FIELDS:
            self.assertEqual(solo_plan(key,{}).enabled(),[key])
            self.assertRaises(ValueError,solo_plan,key,{"travel":True})
        self.assertRaises(ValueError,solo_plan,"enter",{"souvenir":True})
        self.assertRaises(ValueError,solo_plan,"activity",{"timeout":True})
        self.assertRaises(ValueError,solo_plan,"enter",{"reserve":321})
        self.assertRaises(ValueError,solo_plan,"rewards",{"combat":True})
        self.assertEqual(solo_plan("enter",{"combat":True}).enabled(),["enter","rewards"])

    def test_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            db=Preferences(Path(folder))
            db.solo["travel"]={"reserve":99}
            db.solo["enter"]={"combat":True}
            db.save()
            self.assertEqual(Preferences(Path(folder)).solo,db.solo)
            data=json.loads(db.path.read_text("utf8"))
            data["solo"]["enter"]["activity"]=True
            db.path.write_text(json.dumps(data),"utf8")
            restored=Preferences(Path(folder))
            self.assertEqual(restored.solo["enter"],{})
            self.assertEqual(restored.solo["travel"],{"reserve":99})
            self.assertEqual(restored.plan,db.plan)

    def replay(self,key,pages,preview=False,**options):
        actions=[]
        frames=[(page,value) for page,value in pages for _ in range(2)]
        with patch("builtin.Guide") as g:
            g.return_value.detect.side_effect=frames+[frames[-1]]*500
            run_route(lambda:None,actions.append,lambda _:None,preview,
                      iter(i/10 for i in range(1000)).__next__,plan=solo_plan(key,options))
        return actions

    def test_wrong_stage(self):
        for key in ("enter","rewards"):
            for page in ("活跃奖励候选","游戏主界面","硬币记入口","材料分类"):
                self.assertEqual(self.replay(key,[(page,None)]),[])
        self.assertEqual(self.replay("activity",[("魔术舞台交互",None)]),[])
        self.assertEqual(self.replay("travel",[("异象界域·硬币记 VI","100/360")]),[])

    def test_entry_and_settlement(self):
        frames=[("异象界域·硬币记 VI","80/360"),("副本起点",None),("挑战成功","正前方")]
        self.assertEqual(self.replay("enter",frames,combat=True,preview=True),[])
        self.assertEqual(self.replay("enter",frames,combat=True,reserve=41),[])
        self.assertEqual(self.replay("enter",frames),[(1640,1044)])
        self.assertEqual(self.replay("enter",frames,combat=True,reserve=40),[(1640,1044),"W"])
        rewards=[("领取纪念品",None),("本性像素领取确认","40/360")]
        self.assertEqual(self.replay("rewards",rewards),[])
        self.assertEqual(self.replay("rewards",rewards,souvenir=True),["F"])

    def test_strategies(self):
        for options in ({"rotation":"任意按键"},{"walk":4},{"duration":91},{"walk":False}):
            self.assertRaises(ValueError,solo_plan,"enter",options)
        frames=[("异象界域·硬币记 VI","100/360"),("副本起点",None)]+[("副本战斗",None)]*8
        finish=[("挑战成功","正前方")]
        for strategy,first in (("仅普攻","普攻"),("保留 Q","E")):
            actions=self.replay("enter",frames+finish,combat=True,rotation=strategy,walk=0)
            self.assertEqual(actions[1],first)
            self.assertNotIn("Q",actions)
            self.assertNotIn("W",actions)
        self.assertEqual(self.replay("enter",frames+finish,combat=True,walk=2)[1:4],["W","W","E"])
        short=self.replay("enter",frames,combat=True,duration=5)
        self.assertLess(len(short),30)
