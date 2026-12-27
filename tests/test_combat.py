from pathlib import Path
import sys,tempfile,unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from plans import Plan,Preferences,export_profile,read_profile
from combat import CombatScript,Rotation,simulate


class ComboTests(unittest.TestCase):
    def test_user_data(self):
        for kwargs in (dict(combo=[]),dict(combo=["F"]),dict(combo="E"),dict(combo=["Q"]*17),
                       dict(e_interval=True),dict(q_interval=-1),dict(attack_limit=121),
                       dict(attack_limit=0),dict(rotation="file"),dict(duration=4),dict(walk=4)):
            self.assertRaises(ValueError,Plan,**kwargs)

    def test_limits(self):
        self.assertEqual(len(simulate(Plan())),123)
        self.assertEqual(len(simulate(Plan(walk=2,attack_limit=7))),9)
        self.assertEqual(len(simulate(Plan(duration=5))),9)
        self.assertNotIn("Q",[key for _,key in simulate(Plan(rotation="保留 Q"))])

    def test_skill_intervals(self):
        plan=Plan(walk=3,rotation="自定义",combo=["E","Q"],e_interval=4,q_interval=7,attack_limit=6)
        script=CombatScript.from_plan(plan)
        rotation=Rotation(script)
        self.assertEqual([rotation.next_action(t) for t in (0,.3,.6)],["W"]*3)
        self.assertEqual([rotation.next_action(t) for t in (1,2,3,4,5,9,10)],
                         ["E","Q","普攻","普攻","E","Q",None])
        self.assertEqual(Rotation(script).next_action(1),"W")
        self.assertEqual(rotation.walked,3)

    def test_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            db=Preferences(Path(folder))
            db.change(rotation="自定义",combo=["Q","E","普攻"],walk=1,duration=45,q_interval=10)
            original=db.plan
            db.edit("复制","战斗")
            db.change(combo=["普攻"])
            db.save()
            restored=Preferences(Path(folder))
            self.assertEqual(restored.plans["每日一条龙"],original)
            self.assertEqual(restored.plan.rotation_keys,("普攻",))
            out=Path(folder)/"copy.json"
            export_profile(out,"原方案",original)
            self.assertEqual(read_profile(out)[1],original)
