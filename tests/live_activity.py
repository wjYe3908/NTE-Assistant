"""Explicit live check. Only F1 and the activity tab are allowed, once each."""
from pathlib import Path
import sys
import tkinter as tk
from threading import Thread, Event
from queue import Queue

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from runtime import Window, activate_game, gui, key, Stopped
from builtin import run_builtin
from overlay import LogOverlay
from launch import needs_admin
from unittest.mock import patch


def main():
    preview = sys.argv[1:] == ["--preview"]
    if not preview and sys.argv[1:] != ["--check-activity"]:
        raise SystemExit("Explicit --check-activity required")
    output = ROOT / "build" / "live-activity.log"
    root = tk.Tk()
    root.withdraw()
    overlay = LogOverlay(root)
    overlay.begin(preview, "每日活跃度检查")
    queue = Queue()
    stop = Event()
    original = Window.act
    allowed = ["F1", (113,350)]

    def limited(window, action, size):
        if preview or action not in allowed:
            raise Stopped("已拦截检查范围外的操作")
        del allowed[:allowed.index(action)+1]
        original(window, action, size)
        queue.put(f"已发送 {action}")

    def work():
        try:
            if not preview and needs_admin():
                raise Stopped("游戏和助手权限不同")
            handle = activate_game()
            with patch.object(Window, "act", limited):
                result = run_builtin(preview, stop, queue.put, handle, activity_only=True)
            queue.put(result or "检查结束")
        except Exception as error:
            queue.put(type(error).__name__+" "+str(error))
        finally:
            queue.put(None)

    def poll():
        while not queue.empty():
            msg = queue.get()
            if msg is None:
                overlay.finish()
                root.after(2400, root.destroy)
                return
            if isinstance(msg,tuple):
                overlay.show(msg)
                root.update_idletasks()
                style = gui.GetWindowLong(overlay.hwnd,key.GWL_EXSTYLE)
                msg = f"遮罩 {gui.GetWindowRect(overlay.hwnd)} 置顶 {bool(style & key.WS_EX_TOPMOST)} 可见 {gui.IsWindowVisible(overlay.hwnd)}"
            with output.open("a",encoding="utf8") as file:
                print(msg,file=file)
            overlay.append(msg)
        root.after(50,poll)

    output.write_text("开始检查\n",encoding="utf8")
    root.after(300,Thread(target=work,daemon=True).start)
    root.after(50,poll)
    root.mainloop()


if __name__ == "__main__":
    main()
