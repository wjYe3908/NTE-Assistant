"""游戏已提权时通过标准 UAC 启动同权限助手。"""
import win32process
import win32security
from runtime import api, find_game, Stopped


def elevated(process):
    token=win32security.OpenProcessToken(process,win32security.TOKEN_QUERY)
    try:
        return bool(win32security.GetTokenInformation(token,win32security.TokenElevation))
    finally:
        token.Close()


def needs_admin():
    if elevated(api.GetCurrentProcess()):
        return False
    try:
        _,pid=win32process.GetWindowThreadProcessId(find_game())
        game=api.OpenProcess(0x1000,False,pid)
        try:
            return elevated(game)
        finally:
            game.Close()
    except (Stopped,api.error):
        return False




def local_file(value,extensions):
    from pathlib import Path
    path=Path(value)
    if not path.is_absolute() or len(path.drive)!=2 or path.suffix.lower() not in extensions:
        raise ValueError("请选择本机支持的文件格式。")
    if not path.is_file():
        raise ValueError("文件不存在，请重新选择。")
    return path


def shortcuts():
    import ctypes
    from pathlib import Path
    items=[]
    for ident in (0x10,0x19):
        path=ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None,ident,None,0,path)!=0:
            continue
        for name in ("启动异环","异环","異環","Neverness to Everness","NTE"):
            candidate=Path(path.value)/(name+".lnk")
            if candidate.is_file() and candidate not in items:
                items.append(candidate)
    return items


def open_launcher(path):
    import os
    source=local_file(path,(".exe",".lnk"))
    if elevated(api.GetCurrentProcess()):
        raise ValueError("当前助手以管理员身份运行，请从桌面手动启动游戏，避免继承管理员权限。")
    os.startfile(str(source),cwd=str(source.parent))


def capture_test(stop,log,handle):
    from runtime import bind,mss
    import numpy as np
    from time import monotonic
    window=bind(stop,log,handle)
    x,y,w,h=window.rect
    times=[]
    dark=0
    with mss() as camera:
        for _ in range(3):
            window.guard()
            start=monotonic()
            frame=np.asarray(camera.grab((x,y,x+w,y+h)))[:,:,:3]
            window.guard()
            times.append((monotonic()-start)*1000)
            if frame.shape!=(h,w,3):
                raise Stopped("捕获尺寸与游戏窗口不一致")
            dark+=int(np.percentile(frame[h//4:3*h//4:8,w//4:3*w//4:8],99)<10)
            stop.wait(.1)
    log(f"捕获测试 · {w} × {h} · 3 帧 · 平均 {sum(times)/3:.1f} 毫秒")
    if dark==3:
        log("画面持续接近全黑，请检查遮挡、显示模式或加载状态。")
        return "待接管"
    log("已捕获非黑画面。请用识别预览核对具体游戏页面。")
    return "预览"
