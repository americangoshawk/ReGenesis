"""Lock files, which keep a project from being changed in two places at once. See SPEC, "Project Lock Files"."""

import getpass
import json
import os
import re
import socket
import subprocess
import sys
import time
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path

from regenesis import __version__

REMOTE_HOURS = 24       # a lock from another computer is out of date after this
open_windows: set[str] = set()      # the windows of this running app


def lock_file(path: Path) -> Path:
    path = Path(path).resolve()
    return path.with_name(f"{path.name}.lock")


def owner(window_id: str) -> dict:
    try:
        user = getpass.getuser()
    except (OSError, KeyError, ImportError):
        user = ""
    return {"pid": os.getpid(), "user": user, "hostname": this_computer(), "window_id": window_id,
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"), "regenesis_version": __version__}


def this_computer() -> str:
    """Without the network's part of the name, which can change from place to place."""
    return socket.gethostname().split(".")[0]


def read_lock(path: Path) -> dict | None:
    """Who has the project open. None if there is no lock; empty if the lock cannot be read."""
    try:
        data = json.loads(lock_file(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def is_active(info: Mapping) -> bool:
    """Whether the window that made a lock is still open, as far as can be told."""
    try:
        pid, since = info["pid"], datetime.fromisoformat(info["timestamp"]).timestamp()
        if info["hostname"] != this_computer():
            return time.time() - since < REMOTE_HOURS * 3600
        if pid == os.getpid():
            return info["window_id"] in open_windows
        return isinstance(pid, int) and pid > 0 and _running(pid, since)
    except (KeyError, TypeError, ValueError, OverflowError):
        return False


def holder(path: Path, window_id: str) -> dict | None:
    """Who else has the project open now. None if nobody does."""
    info = read_lock(path)
    return info if info and info.get("window_id") != window_id and is_active(info) else None


def take(path: Path, window_id: str) -> bool:
    """Lock a project. False if someone else has it. Where no lock can be written, the project is used without one."""
    file, text = lock_file(path), json.dumps(owner(window_id), indent=1)
    for _ in range(2):
        try:
            with open(file, "x", encoding="utf-8") as new:
                new.write(text)
            return True
        except FileExistsError:
            if holder(path, window_id):
                return False
            try:
                file.unlink()       # out of date, or this window's own
            except OSError:
                return True
        except OSError:
            return True
    return False


def release(path: Path, window_id: str) -> None:
    """Remove a lock, if it is this window's."""
    info = read_lock(path)
    if info and info.get("window_id") == window_id:
        try:
            lock_file(path).unlink()
        except OSError:
            pass


def _running(pid: int, since: float) -> bool:
    """Whether the program that had this number then is still running."""
    if sys.platform == "win32":
        running, started = _look_up_on_windows(pid)
        if not running:
            return False
    else:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return False
        except OSError:
            pass            # it runs, but belongs to someone else
        age = _age(pid)
        started = None if age is None else time.time() - age
    # After a restart another program can have the same number
    return started is None or started <= since + 5


def _age(pid: int) -> float | None:
    """Seconds since a program started. None if that cannot be found out."""
    try:
        text = subprocess.run(["ps", "-o", "etime=", "-p", str(pid)], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    found = re.fullmatch(r"(?:(?:(\d+)-)?(\d+):)?(\d+):(\d+)", text.strip())
    if not found:
        return None
    days, hours, minutes, seconds = (int(n or 0) for n in found.groups())
    return ((days * 24 + hours) * 60 + minutes) * 60 + seconds


def _look_up_on_windows(pid: int) -> tuple[bool, float | None]:
    """Whether a program is running, and when it started, if that can be found out."""
    import ctypes
    from ctypes import wintypes
    kernel, access_denied, still_active = ctypes.WinDLL("kernel32", use_last_error=True), 5, 259
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.OpenProcess.argtypes = wintypes.DWORD, wintypes.BOOL, wintypes.DWORD
    kernel.GetExitCodeProcess.argtypes = wintypes.HANDLE, wintypes.LPDWORD
    kernel.GetProcessTimes.argtypes = wintypes.HANDLE, *[ctypes.POINTER(wintypes.FILETIME)] * 4
    kernel.CloseHandle.argtypes = wintypes.HANDLE,
    handle = kernel.OpenProcess(0x1000, False, pid)     # may only ask about it
    if not handle:
        return ctypes.get_last_error() == access_denied, None
    try:
        code = wintypes.DWORD()
        if kernel.GetExitCodeProcess(handle, ctypes.byref(code)) and code.value != still_active:
            return False, None
        times = [wintypes.FILETIME() for _ in range(4)]
        if not kernel.GetProcessTimes(handle, *map(ctypes.byref, times)):
            return True, None
        # Windows counts in steps of 100 nanoseconds from the year 1601
        return True, ((times[0].dwHighDateTime << 32) + times[0].dwLowDateTime) / 1e7 - 11_644_473_600
    finally:
        kernel.CloseHandle(handle)
