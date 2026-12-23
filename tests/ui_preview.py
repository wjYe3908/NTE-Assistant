from pathlib import Path
import sys
import tkinter as tk
from PIL import ImageGrab
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import main

loop=tk.Tk.mainloop
def preview(root):
    def capture():
        x,y=root.winfo_rootx(),root.winfo_rooty()
        ImageGrab.grab((x,y,x+root.winfo_width(),y+root.winfo_height())).save("build/gui.png")
        root.destroy()
    root.attributes("-topmost",True)
    root.after(700,capture)
    loop(root)
tk.Tk.mainloop=preview
main.main()
