import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from triggers import Watch,describe,monitor
from runtime import Stopped
from unittest.mock import Mock,patch
from plans import Triggers,Preferences


class TriggerTests(unittest.TestCase):
    def feed(self,pages,preview=False,rules=Triggers(True,True)):
        watch=Watch(rules,80,preview)
        actions=[]
        logs=[]
        for t,page in enumerate(pages):
            watch.observe((page,None),actions.append,logs.append,t)
        return actions,logs

    def test_no_input(self):
        for page in ("未知","游戏主界面","挑战成功","本性像素不足","本性像素领取确认","异象空间退出确认"):
            self.assertFalse(self.feed([page]*8)[0])
        for page in ("魔术舞台交互","领取纪念品"):
            self.assertFalse(self.feed([page]*8,True)[0])
            self.assertFalse(self.feed([page]*8,rules=Triggers())[0])
            self.assertFalse(self.feed(([page]*2+["未知"])*5)[0])

    def test_lock_and_rearm(self):
        for prompt,rearm in (("魔术舞台交互","魔术舞台传送落点"),("领取纪念品","副本起点")):
            pages=[prompt]*12+["未知"]*10+[prompt]*8
            self.assertEqual(self.feed(pages)[0],["F"])
            self.assertEqual(self.feed(pages+[rearm]*3+[prompt]*5)[0],["F","F"])

    def test_confirm(self):
        keys,logs=self.feed(["领取纪念品"]*3+["本性像素领取确认"]*12)
        self.assertEqual(keys,["F"])
        self.assertEqual(sum("已打开领取页" in s for s in logs),1)
        self.assertFalse(any("未确认" in s for s in logs))

    def test_monitor_stops_before_press(self):
        with patch("triggers.bind") as bind,patch("triggers.Guide") as guide,patch("triggers.mss"),patch("triggers.check_stop"):
            window=bind.return_value
            window.rect=(0,0,1920,1080)
            window.guard.side_effect=[None]*8+[Stopped("失焦")]
            guide.return_value.detect.return_value=("魔术舞台交互",None)
            with self.assertRaises(Stopped):
                monitor(Triggers(stage=True),40,False,Mock(),Mock(),42)
            window.act.assert_not_called()

    def test_manual_input_wins(self):
        with patch("triggers.bind") as bind,patch("triggers.Guide") as guide,patch("triggers.mss"),patch("triggers.check_stop") as check,patch("triggers.api.GetAsyncKeyState",return_value=0x8000):
            window=bind.return_value
            window.rect=(0,0,1920,1080)
            guide.return_value.detect.return_value=("魔术舞台交互",None)
            check.side_effect=[None]*32+[Stopped("F8")]
            with self.assertRaises(Stopped):
                monitor(Triggers(stage=True,interval=800),40,False,Mock(),Mock(),42)
            window.act.assert_not_called()

    def test_long_watch(self):
        keys,logs=self.feed(["魔术舞台交互"]*10000)
        self.assertEqual(keys,["F"])
        self.assertEqual(len(logs),3)

    def test_balance_and_save(self):
        self.assertIn("2 次",describe("硬币记入口","125/360",Triggers(),80))
        self.assertIsNone(describe("硬币记入口","125/360",Triggers(balance=False),80))
        with tempfile.TemporaryDirectory() as d:
            db=Preferences(Path(d))
            db.triggers=Triggers(stage=True,interval=800)
            db.save()
            self.assertEqual(Preferences(Path(d)).triggers,db.triggers)
        self.assertRaises(ValueError,Triggers,stage=1)
        self.assertRaises(ValueError,Triggers,interval=10)
