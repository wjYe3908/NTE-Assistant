from pathlib import Path
import sys,tempfile,unittest
from unittest.mock import patch
from PIL import Image,ImageDraw,ImageFont
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from accounts import read_uid,fingerprint,verify_frames
from plans import Preferences,export_profile,read_profile
from cooldowns import Cooldowns
from coffee import Vision

UID="123456789012"

def render(width,text):
    h=width*9//16
    f=Image.new("RGB",(int(width*.32),h-int(h*.91)),"#284356")
    ImageDraw.Draw(f).text((width//90,h//20),text,fill="white",font=ImageFont.truetype("arial.ttf",round(h*.018)))
    return np.array(f)


class AccountTests(unittest.TestCase):
    def test_ocr(self):
        rec=Vision().rec
        for w in (1280,1920,2560):
            with self.subTest(width=w):
                self.assertEqual(read_uid(render(w,"UID: "+UID),rec),UID)
        self.assertIsNone(read_uid(render(1920,UID),rec))

    def test_bright_background(self):
        corner=render(2560,"UID: "+UID)
        corner[corner[:,:,0]<100]=180
        self.assertEqual(read_uid(corner,Vision().rec),UID)

    def test_detect_current(self):
        with patch("accounts.read_uid",side_effect=[UID]*3):
            self.assertEqual(verify_frames(lambda:None,None,None),(fingerprint(UID),UID[-4:]))
        with patch("accounts.read_uid",side_effect=[UID,UID,"123456789013"]):
            self.assertRaises(ValueError,verify_frames,lambda:None,None,None)

    def test_guard(self):
        for frames in ([UID,UID,None],[UID,UID,"123456789013"]):
            with patch("accounts.read_uid",side_effect=frames):
                self.assertRaises(ValueError,verify_frames,lambda:None,None,fingerprint(UID))
        with patch("accounts.read_uid",side_effect=[UID]*3):
            verify_frames(lambda:None,None,fingerprint(UID))

    def test_local(self):
        with tempfile.TemporaryDirectory() as d:
            prefs=Preferences(Path(d))
            key=fingerprint(UID)
            prefs.accounts[key]="示例"
            prefs.change(account=key)
            prefs.save()
            self.assertNotIn(UID,prefs.path.read_text("utf8"))
            self.assertEqual(Preferences(Path(d)).plan.account,key)
            path=Path(d)/"example.json"
            export_profile(path,prefs.current,prefs.plan)
            self.assertNotIn(key,path.read_text("utf8"))
            self.assertFalse(read_profile(path)[1].account)

    def test_separate(self):
        with tempfile.TemporaryDirectory() as d:
            shared,a,b=[Cooldowns(Path(d),account=k) for k in ("",fingerprint(UID),fingerprint("123456789013"))]
            shared.configure(["coin"],"间隔分钟",90)
            log=lambda _:None
            shared.complete("coin",log)
            self.assertFalse(a.cooling("coin",log))
            a.complete("coin",log)
            self.assertTrue(a.cooling("coin",log))
            self.assertFalse(b.cooling("coin",log))
            b.complete("coin",log)
            a.clear(["coin"])
            self.assertTrue(shared.cooling("coin",log))
            self.assertTrue(b.cooling("coin",log))
            self.assertFalse(a.cooling("coin",log))
