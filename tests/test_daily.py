import sys,unittest,tempfile
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import daily

class DailyTest(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        old=daily.ROOT
        self.addCleanup(setattr,daily,"ROOT",old)
        daily.ROOT=Path(temp.name)
        self.frames=np.random.default_rng(2).integers(0,255,(3,720,1280),dtype=np.uint8)
        self.plans=[]
        for i,group in enumerate(("activity","reward")):
            steps=[daily.mark(self.frames[i],(400,300)),daily.mark(self.frames[i+1],(600,320),True)]
            daily.save(group,steps)
            self.plans.append((group,daily.load(group)))
    def test_chain(self):
        for preview in [True,False]:
            clicks=[]
            sequence=iter([0,0,1,1,1,1,1,1,2,2,2,2])
            daily.play(self.plans,lambda:self.frames[next(sequence)],clicks.append,print,preview)
            self.assertEqual(clicks,[] if preview else [(400,300)]*2)
    def test_stuck(self):
        clicks=[]
        clock=iter(range(200))
        with self.assertRaisesRegex(ValueError,"未切换"):
            daily.play(self.plans,lambda:self.frames[0],clicks.append,print,clock=lambda:next(clock))
        self.assertEqual(len(clicks),1)
    def test_wrong_screen(self):
        clock=iter(range(200))
        with self.assertRaisesRegex(ValueError,"超时"):
            daily.play(self.plans,lambda:self.frames[2],self.fail,print,clock=lambda:next(clock))
    def test_missing(self):
        with self.assertRaises(ValueError):
            daily.load("pixels")
        with self.assertRaises(ValueError):
            daily.mark(np.zeros((720,1280),np.uint8),(0,0))

    def test_pixels(self):
        first,other,end=self.frames
        button=daily.mark(first,(400,300))
        button["anchor"]=daily.mark(first,(200,100))
        daily.save("pixels",[button,daily.mark(end,(400,300),True)])
        plans=[("pixels",daily.load("pixels"))]
        wrong=first.copy()
        wrong[50:150,100:300]=other[50:150,100:300]
        clock=iter(range(200))
        with self.assertRaisesRegex(ValueError,"超时"):
            daily.play(plans,lambda:wrong,self.fail,print,clock=lambda:next(clock))
        frames=iter([first,first,end,end,end,end])
        clicks=[]
        daily.play(plans,lambda:next(frames),clicks.append,print)
        self.assertEqual(clicks,[(400,300)])

if __name__=="__main__":
    unittest.main()
