from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch,MagicMock
import numpy as np
import cv2 as cv
import live_daily as live


class TestLive(unittest.TestCase):
    def test_capture(self):
        with TemporaryDirectory() as folder:
            rec=live.Recorder(Path(folder))
            rec.frame=np.full((720,1280,4),215,dtype=np.uint8)
            rec.save()
            rec.save()
            self.assertEqual(rec.count,1)
            image=cv.imdecode(np.frombuffer((Path(folder)/"001.jpg").read_bytes(),np.uint8),1)
            self.assertEqual(image.shape,(1152,2048,3))
            self.assertLess(image[-10,80].max(),5)
            self.assertGreater(image[150,80].min(),190)

    def test_dungeon_entrance_only(self):
        with TemporaryDirectory() as folder,patch.object(live,"needs_admin",return_value=False),patch.object(live,"bind") as bind,patch.object(live,"mss") as camera,patch.object(live,"Guide") as guide,patch.object(live,"run_route") as route:
            bind.return_value.rect=(0,0,1280,720)
            camera.return_value.__enter__.return_value.grab.return_value=np.zeros((720,1280,4),dtype=np.uint8)
            args=(Event(),123,MagicMock(),live.Recorder(Path(folder)),Path(folder)/"attempt",live.RunReceipt())
            with patch.object(Event,"wait",return_value=False):
                for page in ("魔术舞台交互","魔术舞台传送落点"):
                    guide.return_value.detect.return_value=(page,None)
                    live.execute(*args,dungeon_only=True)
                    plan=route.call_args.kwargs["plan"]
                    self.assertFalse(plan.income or plan.activity or plan.travel)
                    self.assertEqual(plan.prices(360),(40,))
                route.reset_mock()
                for page in ("游戏主界面","每日活跃度","硬币记入口","异象界域·硬币记 VI","副本起点","副本战斗","领取纪念品","本性像素领取确认","未知"):
                    guide.return_value.detect.return_value=(page,None)
                    with self.assertRaises(live.Stopped):
                        live.execute(*args,dungeon_only=True)
                route.assert_not_called()

    def test_exit_only(self):
        with TemporaryDirectory() as folder,patch.object(live,"needs_admin",return_value=False),patch.object(live,"bind") as bind,patch.object(live,"mss"),patch.object(live,"Guide"),patch.object(live,"run_route") as route,patch.object(live,"after_payment") as after:
            bind.return_value.rect=(0,0,1280,720)
            marker=Path(folder)/"attempt"
            args=(Event(),123,MagicMock(),MagicMock(),marker,live.RunReceipt())
            with self.assertRaises(live.Stopped):
                live.execute(*args,exit_only=True)
            marker.touch()
            live.execute(*args,exit_only=True)
            leave=after.call_args.args[2]
            for p in [(1268,994),(831,746)]:
                with self.assertRaises(live.Stopped):
                    leave(p)
            bind.return_value.act.assert_not_called()
            route.assert_not_called()
            self.assertTrue(marker.exists())

    def test_chain_budget(self):
        with TemporaryDirectory() as folder,patch.object(live,"needs_admin",return_value=False),patch.object(live,"bind") as bind,patch.object(live,"mss") as camera,patch.object(live,"Guide") as guide,patch.object(live,"run_route") as route,patch.object(Event,"wait",return_value=False):
            bind.return_value.rect=(0,0,1280,720)
            camera.return_value.__enter__.return_value.grab.return_value=np.zeros((720,1280,4),dtype=np.uint8)
            marker=Path(folder)/"attempt"
            marker.touch()
            receipt=live.RunReceipt()
            guide.return_value.detect.side_effect=[("魔术舞台交互",None)]*2+[("本性像素领取确认",None)]*4
            guide.return_value.payment_target.return_value=(831,746)
            def run(capture,act,*args,plan,**kwargs):
                self.assertEqual(plan.prices(287),(40,)*7)
                self.assertEqual(plan.prices(39),())
                self.assertEqual(plan.prices(360),(40,)*9)
                with self.assertRaises(live.Stopped):
                    act((1345,746))
                act((831,746))
                receipt.attempts=1
                with self.assertRaises(live.Stopped):
                    act((831,746))
                receipt.panels=1
                act((831,746))
            route.side_effect=run
            live.execute(Event(),123,MagicMock(),live.Recorder(Path(folder)),marker,receipt,dungeon_only=True,chain=True)
            self.assertEqual(bind.return_value.act.call_count,2)
            self.assertTrue(marker.exists())

    def test_single_attempt(self):
        self.assertEqual(live.PLAN.prices(360),(40,))
        self.assertTrue(live.PLAN.can_defer)
        with TemporaryDirectory() as folder,patch.object(live,"needs_admin",return_value=False),patch.object(live,"bind") as bind,patch.object(live,"mss") as camera,patch.object(live,"Guide") as guide,patch.object(live,"run_route") as route:
            bind.return_value.rect=(0,0,1280,720)
            camera.return_value.__enter__.return_value.grab.return_value=np.zeros((720,1280,4),dtype=np.uint8)
            guide.return_value.detect.side_effect=[("游戏主界面",None)]*2+[("本性像素领取确认",None)]*3
            guide.return_value.payment_target.return_value=(110,200)
            def run(capture,act,*args,**kwargs):
                with self.assertRaises(live.Stopped):
                    act((777,200))
                act((110,200))
                with self.assertRaises(FileExistsError):
                    act((110,200))
            route.side_effect=run
            args=(Event(),123,MagicMock(),live.Recorder(Path(folder)),Path(folder)/"attempt",live.RunReceipt())
            live.execute(*args)
            bind.return_value.act.assert_called_once_with((110,200),live.SIZE)
            with self.assertRaises(live.Stopped):
                live.execute(*args)
