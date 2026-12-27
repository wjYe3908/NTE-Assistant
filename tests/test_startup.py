import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock,patch
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from plans import Preferences
from launch import capture_test,local_file,open_launcher
from runtime import choose_game,find_game,Stopped
from startup import Startup


class StartupTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder=Path(temp.name)
        self.addCleanup(choose_game)

    def test_automatic_or_selected(self):
        with patch("runtime.game_windows",return_value=[42,43]) as windows,patch("win32process.GetWindowThreadProcessId",return_value=(50,51)) as owner:
            self.assertRaises(Stopped,find_game)
            self.assertRaises(Stopped,choose_game,99)
            choose_game(43)
            self.assertEqual(find_game(),43)
            owner.return_value=(50,52)
            self.assertRaises(Stopped,find_game)
            windows.return_value=[42]
            self.assertRaises(Stopped,find_game)
            choose_game()
            self.assertEqual(find_game(),42)

    def test_path_and_permissions(self):
        path=self.folder/"异环 测试.exe"
        path.touch()
        self.assertEqual(local_file(path,(".exe",)),path)
        self.assertRaises(ValueError,local_file,"relative.exe",(".exe",))
        self.assertRaises(ValueError,local_file,path,(".lnk",))
        with patch("os.startfile") as start,patch("launch.elevated",return_value=True) as high:
            self.assertRaises(ValueError,open_launcher,path)
            start.assert_not_called()
            high.return_value=False
            open_launcher(path)
            start.assert_called_once_with(str(path),cwd=str(self.folder))
        db=Preferences(self.folder)
        db.launcher=str(path)
        db.banner=str(self.folder/"背景.png")
        db.save()
        self.assertEqual(Preferences(self.folder).launcher,str(path))
        self.assertEqual(Preferences(self.folder).banner,db.banner)

    def test_duplicate_launch(self):
        view=Startup.__new__(Startup)
        view.tip=Mock()
        view.prefs=Mock(launcher="game.exe")
        view.root=None
        view.deadline=0
        with patch("startup.game_windows",return_value=[42]) as windows,patch("startup.messagebox.askokcancel",return_value=True),patch("startup.open_launcher") as launch:
            view.launch()
            launch.assert_not_called()
            windows.return_value=[]
            view.launch()
            view.launch()
            launch.assert_called_once_with("game.exe")

    def test_capture(self):
        with patch("runtime.bind") as bind,patch("runtime.mss") as mss:
            window=bind.return_value
            window.rect=(100,50,1280,720)
            grab=mss.return_value.__enter__.return_value.grab
            frame=np.zeros((720,1280,4),dtype=np.uint8)
            frame[-50:,:300]=255
            grab.return_value=frame
            self.assertEqual(capture_test(Mock(),Mock(),42),"待接管")
            frame[:]=128
            self.assertEqual(capture_test(Mock(),Mock(),42),"预览")
            self.assertEqual(grab.call_count,6)
            window.act.assert_not_called()
            window.guard.side_effect=Stopped("失焦")
            self.assertRaises(Stopped,capture_test,Mock(),Mock(),42)
            self.assertEqual(grab.call_count,6)
