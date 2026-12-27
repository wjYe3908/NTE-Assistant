import sys
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from builtin import run_route
from plans import Plan

LAND="魔术舞台传送落点"
ENTRY="异象界域·硬币记 VI"
START="副本起点"
FIGHT="副本战斗"
WIN="挑战成功"
GIFT="领取纪念品"
CLAIM="本性像素领取确认"


class ArenaTests(unittest.TestCase):
    def replay(self,pages,preview=False,marker="正前方",hud=True,**changes):
        events=[]
        plan=Plan(**dict(dict(approach=True,combat=True,souvenir=True,walk=1),**changes))
        frames=[(p,{ENTRY:"100/360",START:"0/4",WIN:marker}.get(p)) for p in pages for _ in range(2)]
        with patch("builtin.Guide") as g:
            g.return_value.detect.side_effect=frames+[frames[-1]]*500
            g.return_value.matches.return_value=hud
            run_route(lambda:None,events.append,lambda _:None,preview,
                      iter(i/10 for i in range(4000)).__next__,plan=plan)
        return events

    def test_route(self):
        self.assertEqual(self.replay([LAND,"魔术舞台交互",ENTRY,START,FIGHT,FIGHT,WIN,GIFT,CLAIM]),
                         ["W","F",(1640,1044),"W","E","普攻","W","F"])

    def test_walk_before_attacking_even_when_hud_changes(self):
        self.assertEqual(self.replay([ENTRY,START,FIGHT,FIGHT,FIGHT,WIN,GIFT,CLAIM],walk=3),
                         [(1640,1044),"W","W","W","E","W","F"])

    def test_daily_combo(self):
        config=dict(rotation="自定义",combo=("Q","E","Q"),walk=0,attack_limit=4,q_interval=20)
        frames=[ENTRY,ENTRY,START]+[FIGHT]*7
        self.assertEqual(self.replay(frames,**config),[(1640,1044),"Q","E","普攻","普攻"])
        self.assertEqual(self.replay(frames,preview=True,**config),[])
        self.assertEqual(self.replay([ENTRY,ENTRY,START,"未知",FIGHT,WIN,GIFT,CLAIM],**config),
                         [(1640,1044),"Q","E","W","F"])
        self.assertEqual(self.replay([ENTRY,START]+["未知"]*60+[FIGHT],**config),[(1640,1044),"Q"])

    def test_stop(self):
        for p in (LAND,WIN,GIFT,START,FIGHT,CLAIM):
            self.assertEqual(self.replay([p],preview=True),[])
        self.assertEqual(self.replay([LAND],enter=False),[])
        self.assertEqual(self.replay([WIN],marker="左前方"),[])
        self.assertEqual(self.replay([LAND,"游戏主界面"]),["W"])
        self.assertEqual(self.replay([WIN,"未知",GIFT]),["W"])
        self.assertEqual(self.replay([GIFT]),["F"])
        self.assertEqual(self.replay([LAND]),["W"]*6)
        self.assertEqual(self.replay([WIN]),["W"]*6)

    def test_victory_transition(self):
        self.assertEqual(self.replay([ENTRY,START,FIGHT,WIN,"未知",GIFT,CLAIM],marker=None),
                         [(1640,1044),"W","E","F"])
        self.assertEqual(self.replay([ENTRY,START,FIGHT,WIN,"未知",FIGHT],marker=None),
                         [(1640,1044),"W","E"])

    def test_strafing_requires_progress(self):
        for offsets,expected in [([175,175],["D"]),([-175,-110,-20],["A","A","W"]),
                                 ([200,-150],["D"]),([400],[])]:
            sequence=iter([x for x in offsets for _ in range(2)])
            actions=[]
            with patch("builtin.Guide") as factory:
                g=factory.return_value
                def detect(_):
                    n=next(sequence,None)
                    g.hat_offset=n
                    if n is None:
                        return CLAIM,None
                    return WIN,("正前方" if abs(n)<90 else "左前方" if n<0 else "右前方")
                g.detect.side_effect=detect
                run_route(lambda:None,actions.append,lambda _:None,False,plan=Plan(souvenir=True))
            self.assertEqual(actions,expected)

    def test_auto_exit_never_reenters(self):
        for outside in (LAND,"魔术舞台交互","游戏主界面"):
            self.assertEqual(self.replay([ENTRY,START,FIGHT,outside,ENTRY]),[(1640,1044),"W","E"])

    def test_delayed_prompt(self):
        self.assertEqual(self.replay([LAND,"未知","游戏主界面","魔术舞台交互"]),["W","F"])
        self.assertEqual(self.replay([LAND,"未知",LAND,LAND,LAND]),["W"])

    def test_combat(self):
        self.assertEqual(self.replay([START]),[])
        self.assertEqual(self.replay([ENTRY,FIGHT]),[(1640,1044)])
        self.assertEqual(self.replay([ENTRY,START],hud=False),[(1640,1044)])
        self.assertEqual(self.replay([ENTRY,START,"未知",FIGHT]),[(1640,1044),"W"])
        self.assertLessEqual(len(self.replay([ENTRY,START,FIGHT])),124)

    def test_old_and_new_profiles(self):
        import tempfile,json
        from plans import export_profile,read_profile
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"profile.json"
            profile=Plan(approach=True,combat=True,souvenir=True)
            export_profile(path,"test",profile)
            self.assertEqual(read_profile(path)[1],profile)
            data=json.loads(path.read_text("utf-8-sig"))
            for k in ("approach","combat","souvenir","claim_activity"):
                del data["plan"][k]
            path.write_text(json.dumps(data))
            self.assertEqual(read_profile(path)[1],Plan())
            data["plan"]["combat"]=1
            path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                read_profile(path)

    def test_release(self):
        from runtime import Window,Stopped
        window=Window.__new__(Window)
        with patch.object(window,"guard",side_effect=[None,Stopped()]),patch("runtime.send_key") as send:
            with self.assertRaises(Stopped):
                window.act("W",None)
            self.assertEqual([c.args for c in send.call_args_list],[("W",),("W",True)])
