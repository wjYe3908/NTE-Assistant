import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import main
import tkinter as tk

def walk(w):
    for child in w.winfo_children():
        if not isinstance(child,tk.Toplevel):
            yield child
            yield from walk(child)

class Dashboard(unittest.TestCase):
    def test_layout(self):
        def inspect(root):
            root.update()
            widgets=list(walk(root))
            def find(text):
                return next(w for w in widgets if isinstance(w,(tk.Button,tk.Label)) and w.cget('text')==text)
            self.assertTrue(find('开始执行').winfo_ismapped())
            self.assertFalse(find('自动运行').winfo_ismapped())
            for size in (root.winfo_geometry().split('+')[0],'%dx%d'%root.minsize()):
                root.geometry(size)
                root.update()
                for page in ['咖啡店','自定义录制','运行日志','每日任务']:
                    find(page).event_generate('<Button-1>')
                    root.update()
                    visible=[w for w in widgets if w.winfo_ismapped()]
                    print(size,page,[(w.cget("text"),w.winfo_width(),w.winfo_reqwidth()) for w in visible if isinstance(w,(tk.Label,tk.Button)) and w.winfo_width()<w.winfo_reqwidth()-2])
                    self.assertTrue(find('停止  F8').winfo_ismapped())
                    self.assertTrue(any(isinstance(w,tk.Text) and w.winfo_height()>35 for w in visible))
                    self.assertEqual(find('开始执行').winfo_ismapped(),page=='每日任务')
                    self.assertEqual(find('自动运行').winfo_ismapped(),page=='咖啡店')
            root.destroy()
        with patch.object(tk.Tk,'mainloop',inspect),patch.object(main,'find_game',side_effect=main.Stopped):
            main.main()

if __name__=='__main__':
    unittest.main()
