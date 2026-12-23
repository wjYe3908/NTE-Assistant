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


