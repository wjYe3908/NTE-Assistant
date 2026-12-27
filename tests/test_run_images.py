import unittest,sys,tempfile
from pathlib import Path
import cv2 as cv
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from run_images import RunImages,files


class CaptureTests(unittest.TestCase):
    def test_capture(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            rec=RunImages(root,self.fail)
            frame=np.full((720,1280,4),240,np.uint8)
            rec.capture(frame)
            rec.capture(frame)
            rec.capture(frame,True)
            paths=files(root,rec.folder.name)
            self.assertEqual(len(paths),2)
            img=cv.imdecode(np.frombuffer(paths[0].read_bytes(),np.uint8),1)
            self.assertEqual(img.shape,(900,1600,3))
            self.assertLess(img[-15,80].max(),8)
            self.assertGreater(img[140,80].min(),225)
            self.assertTrue((frame==240).all())
            self.assertEqual(files(root,"../"+rec.folder.name),[])
            rec.count=180
            rec.capture(frame,True)
            self.assertEqual(len(files(root,rec.folder.name)),2)
