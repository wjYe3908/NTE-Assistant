import sys,unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw,ImageFont
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from builtin import Guide,run_route
from income import IncomeReader,classify
from plans import Plan,IncomeOnly


CITY=[("都市大亨",182,62),("一咖舍",827,460)]
SHOP=[("一咖舍",175,110),("提取收益",375,725),("补货",223,876)]
REPORT=[("营收报告",1024,315),("确定",1030,846)]


def render(words):
    img=Image.new("RGB",(2048,1152),"#222233")
    d=ImageDraw.Draw(img)
    font=ImageFont.truetype("msyhbd.ttc",34)
    for s,x,y in words:
        d.text((x,y),s,font=font,fill="white",anchor="mm")
    return np.array(img)


class IncomeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g=Guide()
        cls.reader=IncomeReader(cls.g.rec)

    def test_ocr(self):
        for sample in (CITY,SHOP,REPORT):
            words=self.reader.read(render(sample))
            page,point=classify(words)
            expected,target=classify(sample)
            self.assertEqual(page,expected,words)
            self.assertIsNotNone(point,words)
            self.assertLess(max(abs(a-b) for a,b in zip(point,target)),10)

    def test_real_report_layout(self):
        from income import report_screen,close_report_hint
        from unittest.mock import Mock
        def pair(text,score=.9):
            return [(text,score)]*2,None
        frame=np.zeros((1152,2048,3),np.uint8)
        def report(button,amount):
            rec=Mock(side_effect=[pair("营收报告"),pair("收入明细"),pair("店内总营收额"),pair(button,.54),pair(amount)])
            return report_screen(frame,rec)
        self.assertEqual(report("确定","78,158"),"78,158")
        self.assertEqual(report("确定","78,15"),"未读清")
        self.assertIsNone(report("购买","78,158"))
        self.assertTrue(close_report_hint(frame,Mock(return_value=pair("点击空白区域关闭"))))
        self.assertFalse(close_report_hint(frame,Mock(return_value=pair("点击空白区域关闭",.5))))

    def test_reject(self):
        self.assertEqual(classify(SHOP+[("确认购买",1000,562)])[0],"操作确认")
        for words in (SHOP+[("提取收益",470,560)],REPORT+[("确定",910,700)],
                      CITY+[("一咖舍",930,700)],[("提取收益",310,512)],SHOP[:1]+[("提取收益",1200,548)]):
            self.assertIsNone(classify(words)[1])

    def execute(self,pages,plan=None,preview=False):
        observations=iter([p for p in pages for _ in range(3)])
        actions=[]
        logs=[]
        def detect(_):
            cur=next(observations,[])
            if isinstance(cur,str):
                return cur,None
            self.g.frame=cur
            return "未知",None
        with patch("builtin.Guide",return_value=self.g),patch.object(self.g,"detect",side_effect=detect),patch("income.IncomeReader") as reader:
            reader.return_value.read.side_effect=lambda data:data
            status=run_route(lambda:None,actions.append,logs.append,preview,iter(i/4 for i in range(2000)).__next__,plan=plan or IncomeOnly())
        return status,actions

    def test_standalone(self):
        world="游戏主界面"
        overlay=[("点击空白区域关闭",1033,983)]
        result,actions=self.execute([world,CITY,SHOP,REPORT,overlay,overlay,SHOP,CITY,world])
        self.assertEqual(result,"已结束")
        self.assertEqual(actions,["F5",(827,604),(375,725),(1030,846),"ESC","ESC","ESC"])

    def test_daily_continues_only_after_return(self):
        plan=Plan(income=True,travel=False,enter=False,rewards=False)
        world="游戏主界面"
        result,actions=self.execute([SHOP,REPORT,world,world,"活跃奖励已领完"],plan)
        self.assertEqual(actions,[(375,725),(1030,846),"F1"])
        result,actions=self.execute([SHOP,SHOP,SHOP],plan)
        self.assertEqual(result,"待接管")
        self.assertEqual(actions,[(375,725)])

    def test_previews_and_prompts(self):
        for page in ("游戏主界面",SHOP,CITY,REPORT):
            self.assertEqual(self.execute([page],preview=True),("预览",[]))
        self.assertEqual(self.execute([REPORT]),("待接管",[]))
        self.assertEqual(self.execute([SHOP+[("确认购买",1024,800)]]),("待接管",[]))
        self.assertEqual(self.execute([SHOP,REPORT,REPORT,REPORT])[1],[(375,725),(1030,846)])

    def test_quick(self):
        from quickrun import resolve
        preview,groups,plan,confirm=resolve(None,"income")
        self.assertFalse(preview)
        self.assertEqual(groups,["builtin"])
        self.assertIsInstance(plan,IncomeOnly)
        self.assertTrue(confirm)
        self.assertFalse(Plan().income)
        with self.assertRaises(ValueError):
            Plan(income=1)

    def test_no_stage_interaction_before_activity(self):
        plan=Plan(income=True,approach=True)
        result,actions=self.execute([SHOP,REPORT,"魔术舞台交互","魔术舞台交互","材料分类","异象界域·合订本"],plan)
        self.assertEqual(actions,[(375,725),(1030,846),"F1",(113,350)])
        self.assertEqual(result,"待接管")
