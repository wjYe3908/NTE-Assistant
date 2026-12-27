import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from builtin import run_route
from plans import Plan,read_profile,export_profile,Preferences,WaitPreset
from scheduling import Rules
from page_wait import PageWait


class WaitTests(unittest.TestCase):
    def route(self,states,plan,preview=False):
        actions=[]
        logs=[]
        frames=iter(states)
        with patch("builtin.Guide") as mock:
            mock.return_value.detect.side_effect=lambda _:next(frames,states[-1])
            status=run_route(lambda:None,actions.append,logs.append,preview,
                             iter(range(500)).__next__,plan=plan)
        return actions,logs,status

    def test_deadline(self):
        plan=Plan(stage_waits=(5,0,0,0),stage_retries=(1,0,0,0))
        logs=[]
        wait=PageWait(plan,iter([0,4,5,9,10]).__next__,logs.append)
        self.assertTrue(wait.active())
        self.assertFalse(wait.fresh)
        self.assertTrue(wait.active())
        self.assertTrue(wait.fresh)
        self.assertTrue(wait.active())
        self.assertFalse(wait.active())
        self.assertEqual(len(logs),1)

    def test_delayed_frames_must_be_reconfirmed(self):
        plan=Plan(timeout=5,stage_retries=(1,0,0,0))
        unknown=("未知",None)
        world=("游戏主界面",None)
        self.assertEqual(self.route([unknown]*3+[world]*2+[unknown],plan)[0],[])
        self.assertEqual(self.route([unknown]*3+[world]*3+[unknown],plan)[0],["F1"])
        self.assertEqual(self.route([world],plan)[0],["F1"])

    def test_retry_controls(self):
        guide=("探索指南","100/360")
        plan=Plan(timeout=5,reselect_tabs=(True,True),stage_retries=(2,1,1,1))
        actions,logs,status=self.route([guide],plan)
        self.assertEqual(status,"超时")
        self.assertEqual(actions,[(113,350)]*3)
        self.assertEqual(len([l for l in logs if "重新核对" in l]),2)
        self.assertEqual(self.route([guide],plan,True)[0],[])
        self.assertEqual(self.route([guide]*3+[("未知",None),guide],plan)[0],[(113,350)])
        self.assertEqual(self.route([("材料分类",None)],plan)[0],[(340,172)]*2)
        self.assertEqual(self.route([("硬币记入口","120/360")],plan)[0],[(1875,665)])
        self.assertEqual(self.route([("异象界域·硬币记 VI","120/360")],plan)[0],[(1640,1044)])
        self.assertEqual(self.route([("魔术舞台交互",None)],plan)[0],["F"])
        self.assertEqual(self.route([("本性像素不足",None)],plan)[2],"已跳过")

    def test_reward_not_repeated(self):
        plan=Plan(timeout=5,claim_activity=True,reselect_tabs=(True,True),stage_retries=(2,2,2,2))
        actions,logs,status=self.route([("活跃奖励候选",(1755,258))],plan)
        self.assertEqual(actions,[(1755,258)])
        self.assertEqual(status,"待接管")
        self.assertEqual(len([l for l in logs if "重新核对" in l]),2)

    def test_profile_and_rule(self):
        p=Plan(stage_waits=[0,5,90,15],stage_retries=[0,1,2,0],reselect_tabs=[False,True])
        result=Rules(timeout=7).apply(p)
        self.assertEqual([result.wait_seconds(i) for i in range(4)],[7,5,90,15])
        self.assertIn("导航 5 秒 × 2（可重选）",result.wait_summary)
        with tempfile.TemporaryDirectory() as temp:
            dest=Path(temp)/"example.json"
            export_profile(dest,"test",p)
            self.assertEqual(read_profile(dest)[1],p)
        for bad in (dict(stage_waits=[True]*4),dict(stage_retries=[3]*4),
                    dict(stage_waits=[0,4,0,0]),dict(stage_waits=[91]*4),
                    dict(reselect_tabs=[1,True]),dict(stage_retries=[1])):
            self.assertRaises(ValueError,Plan,**bad)

    def test_shared_lifecycle(self):
        with tempfile.TemporaryDirectory() as folder:
            db=Preferences(Path(folder))
            db.change(reserve=40,combat=True)
            first=db.current
            library={"慢速":WaitPreset(30,1,True)}
            db.set_waits(library,dict(wait_sources=("","慢速","慢速","")))
            self.assertEqual(db.plan.reselect_tabs,(False,True))
            self.assertEqual(db.plan.stage_retries,(0,1,1,0))
            running=db.plan
            db.edit("复制","周末")
            db.change(combat=False,reserve=80)
            db.set_waits({"慢速":WaitPreset(26,2)},dict(wait_sources=("","","慢速",""),stage_waits=(0,13,0,0),
                     stage_retries=(0,0,0,0),reselect_tabs=(False,False)))
            self.assertEqual(running.wait_seconds(1),30)
            db.save()
            restored=Preferences(Path(folder))
            self.assertFalse(restored.warning)
            self.assertEqual(restored.plan.stage_waits,(0,13,26,0))
            self.assertEqual(restored.plans[first].stage_waits,(30,26,26,35))
            self.assertEqual(restored.plans[first].stage_retries,(0,2,2,0))
            self.assertEqual(restored.plans[first].reselect_tabs,(False,False))
            self.assertEqual(restored.plan.reserve,80)
            self.assertEqual(restored.plans[first].reserve,40)
            self.assertTrue(restored.plans[first].combat)
            self.assertFalse(restored.plan.combat)
            self.assertEqual(Rules(timeout=9).apply(restored.plan).wait_seconds(2),26)
            path=Path(folder)/"export.json"
            export_profile(path,first,restored.plans[first])
            imported=read_profile(path)[1]
            self.assertEqual(imported.wait_sources,("",)*4)
            self.assertEqual(imported.stage_waits,restored.plans[first].stage_waits)
            self.assertNotIn("慢速",path.read_text("utf8"))
            with self.assertRaises(ValueError):
                restored.set_waits({},dict(wait_sources=("",)*4))
            self.assertEqual(restored.wait_library,db.wait_library)

    def test_missing_library(self):
        import json
        with tempfile.TemporaryDirectory() as folder:
            db=Preferences(Path(folder))
            db.set_waits({"示例":WaitPreset(17,1)},dict(wait_sources=("示例",)*4))
            db.save()
            data=json.loads(db.path.read_text("utf8"))
            del data["wait_library"]
            db.path.write_text(json.dumps(data),"utf8")
            db=Preferences(Path(folder))
            self.assertIn("共享方案",db.warning)
            self.assertFalse(any(db.plan.wait_sources))
            self.assertEqual(db.plan.stage_waits,(17,)*4)
        for args in [(0,1),(12,3),(12,0,True),(False,1)]:
            self.assertRaises(ValueError,WaitPreset,*args)
