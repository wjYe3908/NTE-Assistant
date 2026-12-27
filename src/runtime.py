"""Windows 前台窗口与任务执行器。"""
import ctypes
import re
from time import monotonic,sleep
from combat import ZHENHONG_WALK,ZHENHONG_WALK_SECONDS
import win32api as api
import win32gui as gui
import win32con as key
import numpy as np
from mss import mss

ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
ctypes.windll.user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))


class Stopped(Exception):
    pass


class KeyboardInput(ctypes.Structure):
    _fields_ = [("vk",ctypes.c_ushort),("scan",ctypes.c_ushort),
                ("flags",ctypes.c_ulong),("time",ctypes.c_ulong),
                ("info",ctypes.c_size_t)]


class MouseInput(ctypes.Structure):
    _fields_ = [("x",ctypes.c_long),("y",ctypes.c_long),("data",ctypes.c_ulong),
                ("flags",ctypes.c_ulong),("time",ctypes.c_ulong),("info",ctypes.c_size_t)]


class InputData(ctypes.Union):
    _fields_ = [("keyboard",KeyboardInput),
                ("mouse",MouseInput)]


class Input(ctypes.Structure):
    _fields_ = [("kind",ctypes.c_ulong),("data",InputData)]


def send_key(name,up=False):
    scan={"F":0x21,"F1":0x3b,"F5":0x3f,"ESC":0x01,"W":0x11,"A":0x1e,"D":0x20,"Q":0x10,"E":0x12}[name]
    event=Input(1,InputData(keyboard=KeyboardInput(0,scan,8 | (2 if up else 0),0,0)))
    if ctypes.windll.user32.SendInput(1,ctypes.byref(event),ctypes.sizeof(event))!=1:
        raise Stopped(f"Windows 未能发送 {name}，请检查游戏与助手的运行权限")


def send_mouse(flags):
    event=Input(0,InputData(mouse=MouseInput(flags=flags)))
    if ctypes.windll.user32.SendInput(1,ctypes.byref(event),ctypes.sizeof(event))!=1:
        raise Stopped("Windows 未能发送鼠标输入，请先打开游戏，再通过 start.bat 启动助手")


def check_stop(stop):
    if stop.is_set() or api.GetAsyncKeyState(key.VK_F8) & 0x8001:
        raise Stopped("用户停止")


def is_game(hwnd):
    return (gui.IsWindowVisible(hwnd) and gui.GetClassName(hwnd) == "UnrealWindow"
            and re.match(r"^(异环|異環|Neverness to Everness|NTE)(?:$|[\s\-（(])",
                         gui.GetWindowText(hwnd).strip(),re.I) is not None)


def game_windows():
    matches = []
    def collect(hwnd, _):
        try:
            if is_game(hwnd):
                matches.append(hwnd)
        except gui.error:
            pass  # 枚举期间窗口可能已关闭
    gui.EnumWindows(collect,None)
    return matches


_selected=None


def choose_game(handle=None):
    global _selected
    if handle is None:
        _selected=None
    else:
        import win32process
        if handle not in game_windows():
            raise Stopped("所选异环窗口已关闭")
        _selected=(handle,win32process.GetWindowThreadProcessId(handle))


def find_game():
    matches=game_windows()
    if _selected is not None:
        import win32process
        handle,owner=_selected
        if handle not in matches or win32process.GetWindowThreadProcessId(handle)!=owner:
            raise Stopped("所选窗口已关闭，请到启动页重新选择")
        return handle
    if not matches:
        raise Stopped("未找到异环，请先打开游戏")
    if len(matches)>1:
        raise Stopped("发现多个异环窗口，请到启动页选择")
    return matches[0]


def activate_game():
    # 由收到按钮点击的 GUI 线程切换前台。
    hwnd = find_game()
    if gui.IsIconic(hwnd):
        ctypes.windll.user32.ShowWindowAsync(ctypes.c_void_p(hwnd),key.SW_RESTORE)
    try:
        gui.SetForegroundWindow(hwnd)
    except gui.error:
        pass
    return hwnd


class Window:
    def __init__(self,stop,handle):
        self.stop = stop
        self.handle = handle
        if not is_game(handle) or gui.GetForegroundWindow()!=handle or gui.IsIconic(handle):
            raise Stopped("游戏未处于前台")
        self.rect = self.bounds()
        _,_,w,h = self.rect
        if h < 720 or abs(w/h-16/9) > .018:
            raise Stopped("请设置 16:9 游戏窗口，至少 1280×720")

    def bounds(self):
        x,y = gui.ClientToScreen(self.handle,(0,0))
        _,_,w,h = gui.GetClientRect(self.handle)
        return x,y,w,h

    def guard(self):
        check_stop(self.stop)
        fg=gui.GetForegroundWindow()
        if fg!=self.handle:
            raise Stopped("游戏失焦，前台窗口类型 "+(gui.GetClassName(fg) if fg else "无"))
        if self.bounds()!=self.rect:
            raise Stopped("游戏窗口位置或尺寸发生变化")

    def act(self,action,size):
        self.guard()
        if action=="普攻":
            pt=api.GetCursorPos()
            if gui.WindowFromPoint(pt)!=self.handle:
                raise Stopped("普攻目标被遮挡")
            self.guard()
            send_mouse(key.MOUSEEVENTF_LEFTDOWN)
            try:
                sleep(.05)
            finally:
                send_mouse(key.MOUSEEVENTF_LEFTUP)
            return
        if action==ZHENHONG_WALK:
            send_key("W")
            try:
                deadline=monotonic()+ZHENHONG_WALK_SECONDS
                while (remaining:=deadline-monotonic())>0:
                    sleep(min(.035,remaining))
                    self.guard()
            finally:
                send_key("W",True)
            return
        if isinstance(action,str):
            send_key(action)
            try:
                for _ in range(6 if action=="W" else 3):
                    sleep(.043)
                    self.guard()
            finally:
                send_key(action,True)
            return
        x,y,w,h = self.rect
        pt = x+round(action[0]*w/size[0]),y+round(action[1]*h/size[1])
        api.SetCursorPos(pt)
        sleep(.025)
        self.guard()
        if gui.WindowFromPoint(pt)!=self.handle or api.GetCursorPos()!=pt:
            raise Stopped("鼠标移位或目标被遮挡")
        send_mouse(key.MOUSEEVENTF_LEFTDOWN)
        try:
            sleep(.06)
        finally:
            send_mouse(key.MOUSEEVENTF_LEFTUP)


def bind(stop,log,handle):
    ctypes.windll.user32.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))
    for i in range(120):
        check_stop(stop)
        if gui.GetForegroundWindow()==handle and not gui.IsIconic(handle):
            break
        if i==10:
            log("系统未自动切换，请手动切到异环")
        stop.wait(.05)
    else:
        raise Stopped("未能激活异环，已取消")
    stop.wait(.35)
    check_stop(stop)
    window = Window(stop,handle)
    x,y,w,h = window.rect
    log(window.rect)
    log(f"已绑定 {w}×{h}，F8 停止")
    return window


def run(vision_factory,task,size,preview,stop,log,handle):
    window=bind(stop,log,handle)
    x,y,w,h=window.rect
    vision = vision_factory()
    previous = None
    unknown_since = None
    with mss() as camera:
        start = monotonic()
        while not task.done:
            window.guard()
            img = np.asarray(camera.grab((x,y,x+w,y+h)))[:,:,:3]
            obs = vision.scene(img)
            now = monotonic()-start
            window.guard()
            if obs[0]=="未知":
                if unknown_since is None:
                    unknown_since=now
            else:
                unknown_since=None
            # 过场动画短暂遮挡时只抑制重复日志，动作仍逐帧检查。
            display = ("营业",bool(obs[1]) if preview else None) if obs[0]=="营业" else obs
            if display != previous and (unknown_since is None or now-unknown_since>=2):
                detail=""
                if obs[0]=="营业":
                    if preview:
                        detail="  检测到订单" if obs[1] else "  等待顾客"
                elif obs[1] is not None:
                    detail=(f"  费用 {obs[1][0]}，活力 {obs[1][1]}" if obs[0]=="结算"
                            else f"  活力 {obs[1]}")
                log(("预览" if preview else "画面")+f" · {obs[0]}"+detail)
                previous = display
            if preview:
                if now >= 15:
                    log("预览结束，未发送任何输入")
                    return
            else:
                action = task.step(obs,now)
                if action:
                    window.act(action,size)
            stop.wait(.13 if obs[0]=="营业" else .24)

