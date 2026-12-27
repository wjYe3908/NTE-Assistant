import sys
import unittest
import tempfile
from pathlib import Path
from unittest.mock import Mock,patch
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from appearance import compose,read_image
from plans import Wallpaper,Preferences
from tray import Tray
from notifications import WindowsChannel,Notice,Notifications


class AppearanceTests(unittest.TestCase):
    def test_modes(self):
        art=Image.new("RGB",(6,2),"red")
        art.paste("blue",(3,0,6,2))
        def draw(**options):
            return compose(art,(4,4),Wallpaper(opacity=100,**options))
        self.assertEqual(draw(focus=(0,50)).getpixel((3,0)),(255,0,0))
        self.assertEqual(draw(focus=(100,50)).getpixel((0,0)),(0,0,255))
        self.assertEqual(draw(stretch="等比适应").getpixel((0,0)),(249,249,249))
        self.assertEqual(draw(stretch="原始尺寸").getpixel((3,1)),(0,0,255))
        self.assertEqual(draw(stretch="填充",rotation=90).getpixel((0,3)),(0,0,255))
        self.assertEqual(compose(art,(4,4),Wallpaper(opacity=0)).getpixel((0,0)),(249,249,249))

    def test_local_files(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"测试.png"
            Image.new("RGBA",(4,4),(0,0,0,0)).save(path)
            self.assertEqual(read_image(path).getpixel((1,1)),(249,249,249))
            db=Preferences(Path(folder))
            db.wallpaper=Wallpaper(str(path),80,"填充",180,(20,75))
            db.tray=True
            db.save()
            restored=Preferences(Path(folder))
            self.assertEqual(restored.wallpaper,db.wallpaper)
            self.assertTrue(restored.tray)
            self.assertRaises(ValueError,read_image,"relative.jpg")
        for options in ({"opacity":101},{"rotation":True},{"focus":[-1,50]},{"stretch":"非法"},{"path":0}):
            self.assertRaises(ValueError,Wallpaper,**options)

    def test_failure_does_not_hide(self):
        root=Mock()
        tray=Tray(root,WindowsChannel(root,"test.ico"),Mock(),Mock(),Mock(),Mock())
        with patch.object(tray,"register",side_effect=OSError("test")):
            tray.hide()
        root.withdraw.assert_not_called()
        tray.log.assert_called_once()

    def test_shared_icon(self):
        root=Mock()
        channel=WindowsChannel(root,"test.ico")
        channel.tray=(30,1)
        with patch("notifications.gui.Shell_NotifyIcon") as notify:
            channel.send(Notice("异常","测试"),Notifications())
            self.assertEqual(notify.call_args.args[1][:2],channel.tray)
            notify.assert_called_once()
            root.after.assert_not_called()

    def test_menu(self):
        for choice in range(1,6):
            root=Mock()
            tray=Tray(root,WindowsChannel(root,"test.ico"),Mock(),Mock(),Mock(),Mock())
            with patch.object(tray,"popup",return_value=choice):
                tray.events.append("menu")
                tray.drain()
                self.assertEqual(tray.exit.called,choice==5)
                self.assertEqual(tray.stop.called,choice==4)
                self.assertEqual(root.deiconify.called,choice<4)
                self.assertEqual(tray.switch.called,choice in (2,3))
