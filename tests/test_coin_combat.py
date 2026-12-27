import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2 as cv
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from builtin import run_route
from coin_combat import PORTRAIT,active_zhenhong,fight
from plans import Plan,ZHENHONG
from runtime import Window,Stopped


class CoinCombatTests(unittest.TestCase):
    def test_portrait_needs_active_arc_and_unique_slot(self):
        frame=np.zeros((1152,2048,3),np.uint8)
        face=cv.resize(PORTRAIT,(54,54))[:,:,None]
        frame[514:568,1895:1949]=face
        self.assertFalse(active_zhenhong(frame))
        cv.circle(frame,(1918,548),42,(255,255,255),4)
        self.assertTrue(active_zhenhong(frame))
        frame[373:427,1895:1949]=face
        self.assertFalse(active_zhenhong(frame))
        frame[514:568,1895:1949]=0
        self.assertFalse(active_zhenhong(frame))

    def test_no_full_detection_during_attacks(self):
        for active in (False,True):
            actions=[]
            frames=[("异象界域·硬币记 VI","100/360"),("副本起点",None),
                    ("挑战成功","正前方"),("领取纪念品",None),("本性像素领取确认",None)]
            with patch("builtin.Guide") as factory,patch("coin_combat.active_zhenhong",return_value=active),patch(
                    "coin_combat.end_signal",side_effect=[None,None,None,"win"]) as end:
                g=factory.return_value
                g.detect.side_effect=[item for item in frames for _ in range(2)]
                g.matches.return_value=True
                run_route(lambda:None,actions.append,lambda _:None,False,
                          plan=Plan(rotation=ZHENHONG,combat=True,souvenir=True))
                self.assertEqual(g.detect.call_count,10 if active else 4)
                self.assertEqual(end.call_count,4 if active else 0)
                self.assertEqual(actions,[(1640,1044)]+(["W3","E"]+["普攻"]*3+["W","F"] if active else []))

    def test_limits_and_exit(self):
        for reason,signal,expected in [("outside","outside",[]),("limit",None,["普攻"]*2)]:
            actions=[]
            self.assertEqual(fight(actions.append,lambda:signal,lambda:0,90,3,lambda _:None),reason)
            self.assertEqual(actions,["W3","E"]+expected)
        actions=[]
        self.assertEqual(fight(actions.append,lambda:None,iter([0,3,6]).__next__,5,120,lambda _:None),"timeout")
        self.assertEqual(actions,["W3","E"])

    def test_three_second_walk(self):
        from combat import simulate
        self.assertEqual(simulate(Plan(rotation=ZHENHONG))[:2],[(0,"W3"),(3,"E")])
        w=Window.__new__(Window)
        now=[0.]
        with patch.object(w,"guard"),patch("runtime.send_key") as send,patch(
                "runtime.monotonic",side_effect=lambda:now[0]),patch(
                "runtime.sleep",side_effect=lambda delay:now.__setitem__(0,now[0]+delay)):
            w.act("W3",None)
        self.assertAlmostEqual(now[0],3)
        self.assertEqual([c.args for c in send.call_args_list],[("W",),("W",True)])

    def test_hold_releases_on_stop(self):
        w=Window.__new__(Window)
        with patch.object(w,"guard",side_effect=[None,Stopped()]),patch("runtime.send_key") as send:
            with self.assertRaises(Stopped):
                w.act("W3",None)
            self.assertEqual([c.args for c in send.call_args_list],[("W",),("W",True)])
