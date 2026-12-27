import sys
import tempfile
import unittest
from collections import deque
from pathlib import Path
from unittest.mock import Mock,patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from notifications import Notice,NotificationCenter,WindowsChannel,scheduled_notice,result_notice,gui
from plans import Preferences,Notifications,EVENTS
from builtin import run_route


class NotificationTests(unittest.TestCase):
    def test_preferences(self):
        with tempfile.TemporaryDirectory() as folder:
            db=Preferences(Path(folder))
            self.assertFalse(any(db.notifications.accepts(k) for k in EVENTS))
            db.notifications=Notifications(enabled=True,events=["超时","异常","超时"])
            db.save()
            state=Preferences(Path(folder)).notifications
            self.assertEqual(state.events,("异常","超时"))
            self.assertFalse(state.accepts("已结束"))
            self.assertTrue(state.accepts("异常"))
            self.assertTrue(all(Notifications(enabled=True,events=[]).accepts(k) for k in EVENTS))
            for obj in (dict(enabled=1),dict(events="异常"),dict(events=[[]]),dict(events=["未知"])):
                self.assertRaises(ValueError,Notifications,**obj)

    def test_evidence(self):
        balances=[]
        with patch("builtin.Guide") as g:
            g.return_value.detect.side_effect=[("探索指南","99/360"),("活跃奖励已领完","100/100"),
                ("活跃奖励已领完","100/100"),("硬币记入口","17/360"),("硬币记入口","17/360")]
            outcome=run_route(lambda:None,lambda _:None,lambda _:None,False,balance=balances.append)
        self.assertEqual(outcome,"已跳过")
        self.assertEqual(balances,["17/360"])

    def test_summary(self):
        item=result_notice("每日任务",dict(outcome="待接管",seconds=15,observations=["活跃奖励已领完","本性像素领取确认"],balance="45/360"))
        title,body,style=item.payload(Notifications())
        self.assertIn("需要接管",title)
        self.assertIn("请手动选择",body)
        self.assertIn("45/360",body)
        self.assertTrue(style&gui.NIIF_NOSOUND)
        _,short,style=item.payload(Notifications(summary=False,sound=True))
        self.assertNotIn("45/360",short)
        self.assertNotIn("活跃奖励已领完",short)
        self.assertFalse(style&gui.NIIF_NOSOUND)
        text=Notice("测试","异环"+"🎮"*200).payload(Notifications())[1]
        self.assertLessEqual(len(text.encode("utf-16-le")),510)
        self.assertNotIn("�",text)

    def test_schedule(self):
        self.assertIsNone(scheduled_notice("A","补跑 · 已启动预览"))
        self.assertEqual(scheduled_notice("A","补跑 · 跳过 · 游戏未在前台").event,"定时跳过")
        self.assertEqual(scheduled_notice("B","启动失败 · 错误").event,"异常")

    def center(self):
        center=NotificationCenter.__new__(NotificationCenter)
        center.channel=Mock()
        center.prefs=Mock(notifications=Notifications(enabled=True))
        center.status=Mock()
        center.busy=Mock(return_value=True)
        center.log=Mock()
        center.pending=deque(maxlen=20)
        return center

    def test_delay_coalesce_and_filter(self):
        c=self.center()
        c.submit(scheduled_notice("A","跳过 · 已有任务运行"))
        c.submit(Notice("预览","未选中"))
        c.flush()
        c.channel.send.assert_not_called()
        c.busy.return_value=False
        c.submit(Notice("待接管","副本起点"))
        c.flush()
        c.flush()
        c.channel.send.assert_called_once()
        item=c.channel.send.call_args.args[0]
        self.assertEqual(item.event,"待接管")
        self.assertIn("另有 1 条",item.text)
        c.submit(Notice("异常","异常"))
        c.prefs.notifications=Notifications()
        c.flush()
        c.channel.send.assert_called_once()

    def test_shell_failure(self):
        c=self.center()
        c.busy.return_value=False
        c.channel.send.side_effect=OSError("error")
        c.send(Notice("测试",""))
        c.log.assert_called_once()

    def test_cleanup(self):
        root=Mock()
        channel=WindowsChannel(root,"coffee.ico")
        with patch("notifications.gui.Shell_NotifyIcon") as shell,patch.object(channel,"register") as register:
            channel.registered=(11,15)
            channel.send(Notice("超时","测试"),Notifications())
            self.assertEqual(shell.call_args.args[0],gui.NIM_MODIFY)
            channel.close()
            self.assertEqual(shell.call_args.args,(gui.NIM_DELETE,(11,15)))
            root.after_cancel.assert_called_once()
            register.assert_not_called()
