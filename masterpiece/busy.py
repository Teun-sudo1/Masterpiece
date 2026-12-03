"""Is now a bad moment to change the wallpaper? ("Not while I'm busy")

Busy means: a full-screen app, game or presentation (Windows' own "do not disturb" state), or
a camera or microphone in use (a video call). Only reads what Windows already records; nothing
is watched or sent anywhere.
"""

from __future__ import annotations

import ctypes
import sys

# SHQueryUserNotificationState: what Windows itself uses to hold back notifications
QUNS_BUSY = 2                    # a full-screen app (not a game)
QUNS_RUNNING_D3D_FULL_SCREEN = 3  # a full-screen game
QUNS_PRESENTATION_MODE = 4       # "presentation settings" on, or a slide show
QUNS_APP = 7                     # a full-screen Windows Store app
FULL_SCREEN = {QUNS_BUSY: "a full-screen app", QUNS_RUNNING_D3D_FULL_SCREEN: "a full-screen game",
               QUNS_PRESENTATION_MODE: "a presentation", QUNS_APP: "a full-screen app"}

CONSENT = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore"


def full_screen() -> str:
    """'a full-screen app' / 'a full-screen game' / 'a presentation', or ''."""
    if sys.platform != "win32":
        return ""
    try:
        state = ctypes.c_int(0)
        if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)) != 0:
            return ""
        return FULL_SCREEN.get(state.value, "")
    except (OSError, AttributeError):
        return ""


MAX_CALL_HOURS = 8               # "in use" for longer than this: a record left behind by a crash


def _fresh(filetime: int) -> bool:
    """Started within the last few hours? (Windows FILETIME: 100 ns steps since 1601.)"""
    import time
    started = filetime / 1e7 - 11644473600
    return 0 <= time.time() - started <= MAX_CALL_HOURS * 3600


def _still_there(path: str) -> bool:
    """A program outside the Store ('NonPackaged\\C:#…#app.exe') that has since been updated
    or removed can't be in a call: its old record doesn't count."""
    import os
    leaf = path.rsplit("\\", 1)[-1]
    if "\\NonPackaged\\" not in path or "#" not in leaf:
        return True
    return os.path.exists(leaf.replace("#", "\\"))


def _in_use(kind: str) -> bool:
    """Is any app using the camera ("webcam") or microphone right now? Windows notes for each
    app when it started and stopped using it; still in use = started but not stopped."""
    try:
        import winreg
    except ImportError:
        return False

    def scan(path: str, depth: int) -> bool:
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, path)
        except OSError:
            return False
        with key:
            try:
                start = winreg.QueryValueEx(key, "LastUsedTimeStart")[0]
                stop = winreg.QueryValueEx(key, "LastUsedTimeStop")[0]
                if start and not stop and _fresh(start) and _still_there(path):
                    return True
            except OSError:
                pass
            if depth <= 0:
                return False
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(key, i)
                except OSError:
                    return False
                if scan(f"{path}\\{sub}", depth - 1):
                    return True
                i += 1

    return scan(f"{CONSENT}\\{kind}", 2)      # apps, and NonPackaged\<program> one level down


def in_call() -> str:
    """'a video call' when the camera is on, 'a call' when only the microphone is, else ''."""
    if _in_use("webcam"):
        return "a video call"
    if _in_use("microphone"):
        return "a call"
    return ""


def reason() -> str:
    """Why now is a bad moment ('' = it's fine)."""
    return full_screen() or in_call()
