import sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from hotkeys import GlobalKeys,KeyPage,validated,parse,from_event
from plans import Preferences
from floating import Viewer


class KeyTests(unittest.TestCase):
    def test_defaults(self):
        with tempfile.TemporaryDirectory() as folder:
            db=Preferences(Path(folder))
            self.assertFalse(any(mode=="全局" for mode,key in db.keys.values()))
            db.keys=validated({"watch":["全局","Ctrl+Shift+F2"],"mark":["录制","F5"]})
            db.save()
            self.assertEqual(db.keys,Preferences(Path(folder)).keys)

    def test_conflicts(self):
        for item in ({"watch":["窗口","Ctrl+P"]},{"watch":["全局","Ctrl+C"]},
                     {"watch":["全局","F8"]},{"watch":["全局","F9"]},
                     {"anchor":["录制","Ctrl+F3"]},{"watch":["窗口","a"]},
                     {"watch":["窗口","Alt+F4"]},{"end":["录制",""]}):
            self.assertRaises(ValueError,validated,item)

    def test_profile_lifecycle(self):
        with tempfile.TemporaryDirectory() as folder:
            prefs=Preferences(Path(folder))
            old=prefs.current
            binding="profile:"+old
            for key in ("Ctrl+P","F8","F9"):
                self.assertRaises(ValueError,validated,{binding:("窗口",key)},prefs.plans)
            self.assertRaises(ValueError,validated,{"profile:不存在":("全局","Ctrl+Y")},prefs.plans)
            prefs.keys=validated({binding:("全局","Ctrl+Shift+7")},prefs.plans)
            prefs.edit("重命名","工作:日")
            prefs.save()
            loaded=Preferences(Path(folder))
            self.assertNotIn(binding,loaded.keys)
            self.assertEqual(loaded.keys["profile:工作:日"],("全局","Ctrl+Shift+7"))
            loaded.edit("复制","副本")
            self.assertNotIn("profile:副本",loaded.keys)
            loaded.current="工作:日"
            loaded.edit("删除")
            self.assertNotIn("profile:工作:日",loaded.keys)

    def test_history_scope(self):
        from plans import History
        with tempfile.TemporaryDirectory() as folder:
            h=History(Path(folder))
            h.record("A",["one"])
            h.record("热键",["two"],profile="A")
            h.record("定时运行 · AB",["A"],profile="AB")
            h=History(Path(folder))
            self.assertEqual(len(h.search()),3)
            self.assertEqual([r["task"] for r in h.search(profile="A")],["热键"])
            self.assertEqual(h.search("one",profile="A"),[])

    def test_event(self):
        self.assertEqual(from_event(SimpleNamespace(keysym="p",state=4)),"Ctrl+P")
        self.assertEqual(parse("Ctrl+Shift+F2"),(6,113))
        self.assertEqual(parse("Alt+K"),(1,75))

    def test_register_conflict_rolls_back(self):
        g=GlobalKeys.__new__(GlobalKeys)
        g.hwnd=55
        g.next_id=100
        g.actions={99:("stop","F5")}
        g.user=Mock()
        g.user.RegisterHotKey.side_effect=[True,False]
        with self.assertRaises(ValueError):
            g.replace({"daily":("全局","Ctrl+D"),"watch":("全局","Ctrl+J")})
        self.assertEqual(g.actions,{99:("stop","F5")})
        g.user.UnregisterHotKey.assert_called_once_with(55,100)
        g.replace({})
        g.user.UnregisterHotKey.assert_called_with(55,99)

    def test_busy_stop(self):
        page=KeyPage.__new__(KeyPage)
        page.busy=lambda:True
        page.invoke=Mock()
        page.fire("daily")
        page.fire("stop")
        page.invoke.assert_called_once_with("stop")

    def test_video_controls(self):
        viewer=Viewer()
        with patch.object(viewer,"window",return_value=123),patch("floating.gui.IsIconic",return_value=False),patch("floating.gui.PostMessage") as send:
            self.assertTrue(viewer.command("forward"))
            send.assert_called_once_with(123,0x8041,3,0)
