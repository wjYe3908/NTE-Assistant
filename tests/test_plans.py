import sys,unittest,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from plans import Preferences, Plan, History, export_profile, read_profile
from builtin import run_route


class Profiles(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder=Path(folder.name)

    def test_crud(self):
        db=Preferences(self.folder)
        db.change(reserve=80)
        db.edit("复制","第二份")
        db.change(travel=False)
        db.edit("重命名","仅副本")
        db.compact=True
        db.overlay=False
        db.save()
        db=Preferences(self.folder)
        self.assertEqual(db.current,"仅副本")
        self.assertEqual(db.plan.threshold,120)
        self.assertFalse(db.plan.travel)
        self.assertTrue(db.plans["每日一条龙"].travel)
        self.assertFalse(db.overlay)
        self.assertTrue(db.compact)
        db.edit("删除")
        with self.assertRaises(ValueError):
            db.edit("新建","每日一条龙")
        db.edit("删除")
        with self.assertRaises(ValueError):
            db.edit("删除")

    def test_profile_transfer(self):
        path=self.folder/"profile.json"
        plan=Plan(activity=False,reserve=30)
        export_profile(path,"我的配置",plan)
        self.assertEqual(read_profile(path),("我的配置",plan))
        source=path.read_text("utf8")
        for invalid in [source.replace("30","-1"),source.replace("false","1"),source.replace('"name":','"command":"other","name":'),"x"*20000]:
            path.write_text(invalid,"utf8")
            with self.assertRaises(ValueError):
                read_profile(path)

    def test_invalid(self):
        for change in (dict(timeout=1),dict(reserve=-1),dict(reserve=321),dict(travel=1)):
            with self.assertRaises(ValueError):
                Plan(**change)
        (self.folder/"dashboard.json").write_text("bad")
        self.assertTrue(Preferences(self.folder).warning)

    def test_history_filter(self):
        db=History(self.folder)
        db.record("日常",["页面未响应"],"超时",7.13)
        db.record("测试",["Hello"],"预览",2.9)
        self.assertEqual(db.search("响应","超时")[0]["seconds"],7.1)
        self.assertEqual(db.search("HELLO")[0]["task"],"测试")
        self.assertFalse(db.search(status="超时",date="2000-01-01"))

    def test_history(self):
        db=History(self.folder)
        for i in range(51):
            db.record(str(i),["line"]*110)
        db=History(self.folder)
        self.assertEqual(len(db.rows),50)
        self.assertEqual(db.rows[0]["task"],"50")
        self.assertEqual(len(db.rows[-1]["log"].splitlines()),100)

    def simulate(self,plan,pages):
        actions=[]
        logs=[]
        with patch("builtin.Guide") as guide:
            guide.return_value.detect.side_effect=[p for p in pages for _ in range(2)]
            run_route(lambda:None,actions.append,logs.append,False,iter(range(300)).__next__,plan=plan)
        return actions,logs

    def test_limit(self):
        for page in ("硬币记入口","异象界域·合订本","异象界域·硬币记 VI"):
            actions,logs=self.simulate(Plan(reserve=80),[(page,"119/360")])
            self.assertEqual(actions,[])
            self.assertIn("120",logs[-1])
        actions,_=self.simulate(Plan(reserve=80),[("异象界域·硬币记 VI","120/360"),("副本起点",None)])
        self.assertEqual(actions,[(1640,1044)])

    def test_partial(self):
        for plan,page in [(Plan(enter=False),"魔术舞台交互"),(Plan(travel=False),"硬币记入口"),
                          (Plan().starting_at("enter"),"游戏主界面"),(Plan().starting_at("rewards"),"异象界域·硬币记 VI")]:
            self.assertEqual(self.simulate(plan,[(page,"120/360")])[0],[])
        actions,_=self.simulate(Plan(activity=False),[("探索指南",None),("硬币记入口","9/360")])
        self.assertEqual(actions,[(113,649)])

if __name__=="__main__":
    unittest.main()
