import sys,tempfile,unittest
from datetime import datetime,timedelta
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import daily
from cooldowns import Cooldowns,next_time,route_scopes
from plans import Plan,IncomeOnly,Preferences
from builtin import run_route
from scheduling import Item


class CooldownTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.now=datetime(2026,12,31,4,0)
        self.db=Cooldowns(self.folder,lambda:self.now)
        local=patch("daily.ROOT",self.folder)
        local.start()
        self.addCleanup(local.stop)
        self.logs=[]
        self.log=self.logs.append

    def test_boundaries(self):
        self.assertEqual(next_time("每日定时",240,self.now.isoformat()),datetime(2027,1,1,4))
        self.assertEqual(next_time("每日定时",241,self.now.isoformat()),self.now+timedelta(minutes=1))
        for mode,v in (("每日定时",1440),("间隔分钟",0),("间隔分钟",10081),("未知",1)):
            self.assertRaises(ValueError,self.db.configure,["coin"],mode,v)
        self.db.complete("coin",self.log)
        self.assertFalse(self.db.cooling("coin",self.log))
        self.db.configure(["coin"],"间隔分钟",15)
        self.assertTrue(self.db.cooling("coin",self.log))
        self.now+=timedelta(minutes=15)
        self.assertFalse(self.db.cooling("coin",self.log))

    def test_isolation(self):
        self.db.configure(["coin","activity","income"],"每日定时",240)
        self.db.complete("activity",self.log)
        p=Plan(income=True,claim_activity=True,mission_points=True,souvenir=True,
               leave=True,payout="普通 40",defer_activity=True)
        active=self.db.prepare(p,self.log)
        self.assertTrue(active.activity)
        self.assertFalse(active.claim_activity or active.mission_points or active.can_defer)
        self.db.complete("coin",self.log)
        self.assertIsInstance(self.db.prepare(p,self.log),IncomeOnly)
        self.db.complete("income",self.log)
        self.assertIsNone(self.db.prepare(p,self.log))
        self.assertIsNone(self.db.prepare(IncomeOnly(),self.log))
        self.db.clear(["activity"])
        active=self.db.prepare(p,self.log)
        self.assertEqual(active.enabled(),["activity"])
        self.assertFalse(active.income)
        self.assertEqual(self.db.status("activity")[:3],("每日定时",240,""))

    def test_recording(self):
        name="record:reward"
        path=self.folder/"reward.json"
        path.write_bytes(b"version1")
        self.db.configure([name],"间隔分钟",5)
        plans=[("reward",[({"end":True},None)])]
        with patch("daily.locate",return_value=(5,4)):
            daily.play(plans,lambda:None,self.fail,self.log,True,cooldowns=self.db)
            self.assertFalse(self.db.cooling(name,self.log))
            self.assertEqual(daily.play(plans,lambda:None,self.fail,self.log,cooldowns=self.db),"已结束")
            self.assertEqual(daily.play(plans,self.fail,self.fail,self.log,cooldowns=self.db),"已跳过")
        path.write_bytes(b"version2")
        self.assertFalse(self.db.cooling(name,self.log))

    def test_activity(self):
        plan=Plan(travel=False,enter=False,rewards=False)
        self.db.configure(["activity"],"间隔分钟",60)
        with patch("builtin.Guide") as g:
            g.return_value.detect.return_value=("活跃奖励已领完","100/100")
            run_route(lambda:None,self.fail,self.log,True,plan=plan,cooldowns=self.db)
            self.assertFalse(self.db.cooling("activity",self.log))
            run_route(lambda:None,self.fail,self.log,False,plan=plan,cooldowns=self.db)
            self.assertTrue(self.db.cooling("activity",self.log))
            self.assertEqual(run_route(self.fail,self.fail,self.log,False,plan=plan,cooldowns=self.db),"已跳过")

    def test_income_failure(self):
        with patch("builtin.Guide"),patch("builtin.collect_income",side_effect=["待接管","已结束"]):
            for expected in ("待接管","已结束"):
                outcome=run_route(self.fail,self.fail,self.log,False,plan=IncomeOnly(),cooldowns=self.db)
                self.assertEqual(outcome,expected)
                self.assertEqual(bool(self.db.status("income")[2]),expected=="已结束")

    def test_scope(self):
        prefs=Preferences(self.folder)
        prefs.trees={"测试":[Item("link","二级"),Item("record","entry",enabled=False)],
                     "二级":[Item("record","reward"),Item("profile","仅检查活跃度")]}
        self.assertEqual(route_scopes(prefs)["计划 · 测试"],{"record:reward","activity"})
