from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
"""短暂显示测试日志层，检查原生窗口属性，不操作游戏。"""
import tkinter as tk
from runtime import api,gui,key,find_game,Stopped
from overlay import LogOverlay,placement,drag_box,encode_layout,LayoutEditor,fit_line
from plans import Display,Preferences
import unittest,tempfile

class PlacementTests(unittest.TestCase):
    def test_fit(self):
        self.assertEqual(fit_line("一二三四五",4,len),"一二三…")
        self.assertEqual(fit_line("一\n二",4,len),"一 二")

    def test_custom(self):
        area=(-1920,-50,0,990)
        original=(-1800,70,590,230)
        layout=encode_layout(original,area)
        display=Display(layout=layout,background="#ffeedd",border=True)
        self.assertEqual(placement((-1920,0,1600,900),area,display)[:4],original)
        x,y,w,h,_=placement((0,0,1280,720),(0,0,1280,720),display)
        self.assertEqual((x,w),(80,393))
        self.assertLessEqual(y+h,720)
        self.assertEqual(drag_box(original,area,"",-9999,9999),(-1920,760,590,230))
        self.assertEqual(drag_box(original,area,"nw",-9999,-9999),(-1920,-50,710,350))
        self.assertEqual(drag_box(original,area,"se",-9999,-9999),(-1800,70,300,110))
        for edge in ("n","s","e","w","ne","nw","se","sw"):
            for delta in (-5000,5000):
                x,y,w,h=drag_box(original,area,edge,delta,delta)
                self.assertTrue(-1920<=x<=x+w<=0 and -50<=y<=y+h<=990)
                self.assertTrue(w>=300 and h>=110)
        with tempfile.TemporaryDirectory() as folder:
            db=Preferences(Path(folder))
            db.display=display
            db.save()
            self.assertEqual(Preferences(Path(folder)).display,display)

    def test_invalid(self):
        for layout in ((-1,0,30,40),(0,1,3),(0,0,0,1),(0,5000,100,5001),("0",0,1,1),False):
            self.assertRaises(ValueError,Display,layout=layout)
        for kwargs in (dict(background="red"),dict(text="#ffffff00"),dict(border=1),dict(heading=None)):
            self.assertRaises(ValueError,Display,**kwargs)

    def test_corners(self):
        for corner in ("左上","右上","左下","右下"):
            rect=(-1620,120,1280,720)
            work=(-1920,0,0,1040)
            x,y,w,h,size=placement(rect,work,Display(corner=corner,dock=True,size=18,rows=6))
            self.assertEqual(x,-1610 if corner[0]=="左" else -350-w)
            self.assertEqual(y,130 if corner[1]=="上" else 830-h)
            self.assertEqual(size,18)
            self.assertLessEqual(h,700)
            self.assertGreaterEqual(h,6*18)

    def test_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            db=Preferences(Path(folder))
            db.display=Display("右上",55,16,3,0,True)
            db.save()
            self.assertEqual(Preferences(Path(folder)).display,db.display)
        for kwargs in (dict(opacity=0),dict(rows=True),dict(linger=-1),dict(size=100),dict(corner="错")):
            self.assertRaises(ValueError,Display,**kwargs)


def test_overlay():
    root=tk.Tk()
    errors=[]
    root.report_callback_exception=lambda t,e,tb:errors.append(str(e))
    root.withdraw()
    overlay=LogOverlay(root)
    root.update()
    before=gui.GetForegroundWindow()
    overlay.begin(True)
    overlay.show((0,0,2048,1152))
    for s in ("正在加载识别模型…","已绑定 2048×1152，F8 停止","预览 · 关卡  数值 622","置顶日志测试"):
        overlay.append(s)
    root.update()
    hwnd=overlay.hwnd
    x,y,r,b=gui.GetWindowRect(hwnd)
    style=gui.GetWindowLong(hwnd,key.GWL_EXSTYLE)
    print((x,y,r,b),hex(style),overlay.body.winfo_height(),overlay.body.winfo_reqheight())
    work=api.GetMonitorInfo(api.MonitorFromWindow(hwnd))["Work"]
    assert gui.IsWindowVisible(hwnd) and x==work[0]+14 and b==work[3]-14
    assert overlay.body_font.cget("size")==-19
    for flag in (key.WS_EX_TRANSPARENT,key.WS_EX_NOACTIVATE,key.WS_EX_TOPMOST,key.WS_EX_LAYERED):
        assert style & flag
    assert gui.GetForegroundWindow()==before
    assert gui.WindowFromPoint((x+50,y+50))!=hwnd
    assert overlay.body.winfo_height()>=overlay.body.winfo_reqheight()
    overlay.finish()
    overlay.begin(False)
    overlay.show((0,0,1280,720))
    root.update()
    print(gui.GetWindowRect(hwnd))
    assert gui.GetWindowRect(hwnd)==(work[0]+10,work[3]-130,work[0]+410,work[3]-10)
    overlay.settings=Display("右上",55,16,2,0,True)
    overlay.begin(False)
    overlay.show((work[0]+20,work[1]+20,960,540))
    for text in ("一","二","三"):
        overlay.append(text)
    root.update()
    assert list(overlay.lines)==["二","三"]
    assert abs(float(overlay.win.attributes("-alpha"))-.55)<.01
    assert gui.GetWindowRect(hwnd)[1]==work[1]+30
    overlay.finish()
    root.update()
    assert overlay.win.attributes("-alpha")==0
    saved=[]
    rect=(work[0]+20,work[1]+20,960,540)
    cfg=Display(dock=True,border=True,elapsed=True,stage=True,resolution=True,heading="#66ff88",text="#fffddd",background="#222222")
    editor=LayoutEditor(overlay,rect,cfg,saved.append)
    root.update()
    def check():
        x,y,w,h=editor.box
        actual=gui.GetWindowRect(editor.hwnd)
        assert actual==(x,y,x+w,y+h),(actual,editor.box)
    check()
    win=editor.win
    for a,b in ((1,1),(200,1),(1,60),(399,119),(399,1)):
        win.event_generate("<Motion>",x=a,y=b)
        root.update()
    win.event_generate("<ButtonPress-1>",x=50,y=50)
    win.event_generate("<B1-Motion>",x=140,y=-60)
    win.event_generate("<ButtonRelease-1>",x=140,y=-60)
    root.update()
    check()
    assert editor.box[:2]==(rect[0]+100,rect[1]+420-editor.box[3]),editor.box
    height=editor.box[3]
    win.event_generate("<ButtonPress-1>",x=399,y=height-1)
    win.event_generate("<B1-Motion>",x=459,y=height+49)
    win.event_generate("<ButtonRelease-1>",x=459,y=height+49)
    root.update()
    check()
    assert editor.box[2:]==(460,height+50),editor.box
    win.event_generate("<Button-3>",x=60,y=50)
    root.update()
    assert len(saved)==1 and not root.grab_current()
    from dataclasses import replace
    overlay.settings=replace(cfg,layout=saved[0])
    overlay.begin(True)
    overlay.show(rect)
    root.update()
    x,y,w,h=editor.box
    assert gui.GetWindowRect(hwnd)==(x,y,x+w,y+h)
    assert gui.GetWindowLong(hwnd,key.GWL_EXSTYLE)&key.WS_EX_TRANSPARENT
    assert overlay.body.cget("fg")==cfg.text and overlay.head.cget("bg")==cfg.background
    assert int(overlay.win.cget("highlightthickness"))==1
    overlay.page="挑战成功"
    overlay.refresh_metrics()
    assert overlay.metrics.winfo_ismapped()
    assert "挑战成功" in overlay.metrics.cget("text") and "960×540" in overlay.metrics.cget("text")
    assert overlay.ticker is not None
    for line in ["前一条"]*4+["最新一条"+"测试"*100]:
        overlay.append(line)
    root.update()
    assert overlay.body.cget("text").splitlines()[-1].startswith("最新一条")
    assert overlay.body.cget("text").endswith("…")
    assert overlay.body.winfo_reqheight()<=overlay.body.winfo_height()
    overlay.finish("待接管")
    assert "待接管" in overlay.head.cget("text") and overlay.ticker is None
    overlay.hide()
    root.destroy()
    assert not errors,errors

if __name__=="__main__":
    try:
        print("Game HWND",find_game())
    except Stopped as exc:
        print(exc)
    test_overlay()
    print("OK")

