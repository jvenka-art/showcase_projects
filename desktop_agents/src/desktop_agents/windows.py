"""Bounded Windows adapter. Never executes LLM-generated shell commands."""

import ctypes
from ctypes import wintypes
from io import BytesIO
import os
import subprocess
import time
from .models import Action, Frame, APPS


class WindowsDesktop:
    def __init__(self):
        if os.name != "nt":
            raise OSError("This adapter requires Windows")
        import pyautogui
        import psutil
        self.gui, self.psutil = pyautogui, psutil
        self.gui.FAILSAFE = True
        self.gui.PAUSE = .15
        self.user = ctypes.WinDLL("user32", use_last_error=True)
        self.user.GetForegroundWindow.restype = wintypes.HWND
        self.user.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        self.user.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        self.user.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        self.user.WindowFromPoint.argtypes = [wintypes.POINT]
        self.user.WindowFromPoint.restype = wintypes.HWND
        self.user.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        self.user.GetAncestor.restype = wintypes.HWND
        self.app = None
        self.last = None

    def open(self, app):
        if app not in APPS:
            raise ValueError("App is not allowlisted")
        executable = {"notepad": "notepad.exe", "calculator": "calc.exe", "paint": "mspaint.exe"}[app]
        path = os.path.join(os.environ["SystemRoot"], "System32", executable)
        # Fixed OS executable only; no user/model arguments and no shell.
        subprocess.Popen([path], shell=False)
        self.app, self.last = app, None
        time.sleep(1.5)

    def _target(self):
        if not self.app:
            raise RuntimeError("Open an app before observing")
        hwnd = self.user.GetForegroundWindow()
        pid = wintypes.DWORD()
        self.user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        name = self.psutil.Process(pid.value).name().lower()
        allowed = {"notepad": {"notepad.exe"}, "calculator": {"calculatorapp.exe", "calculator.exe"},
                   "paint": {"mspaint.exe", "paintstudio.view.exe"}}[self.app]
        if name not in allowed:
            raise RuntimeError("Selected app lost focus. Focus it and run again; no input was sent.")
        rect = wintypes.RECT()
        if not self.user.GetWindowRect(hwnd, ctypes.byref(rect)):
            raise RuntimeError("Cannot read target bounds")
        width, height = self.gui.size()
        bounds = (max(0, rect.left), max(0, rect.top), min(width, rect.right), min(height, rect.bottom))
        if bounds[2] <= bounds[0] or bounds[3] <= bounds[1]:
            raise RuntimeError("Target must be visible on the primary monitor")
        title = ctypes.create_unicode_buffer(1024)
        self.user.GetWindowTextW(hwnd, title, 1024)
        return hwnd, bounds, title.value

    def capture(self):
        hwnd, bounds, title = self._target()
        left, top, right, bottom = bounds
        image = self.gui.screenshot(region=(left, top, right-left, bottom-top))
        # Bound image transfer size; normalized action coordinates map to original bounds.
        image.thumbnail((1400, 1000))
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        self.last = (hwnd, bounds)
        return Frame(buffer.getvalue(), image.width, image.height, title)

    def execute(self, action: Action):
        hwnd, bounds, _ = self._target()
        if self.last != (hwnd, bounds):
            raise RuntimeError("Window moved or changed after observation; rerun")
        if action.kind == "click":
            left, top, right, bottom = bounds
            x, y = left + int(action.x*(right-left-1)), top + int(action.y*(bottom-top-1))
            pointed = self.user.WindowFromPoint(wintypes.POINT(x, y))
            if self.user.GetAncestor(pointed, 2) != hwnd:
                raise RuntimeError("Another window covers the requested click")
            self.gui.click(x, y)
        elif action.kind == "type":
            for start in range(0, len(action.text), 25):
                if self._target()[0] != hwnd:
                    raise RuntimeError("Focus changed while typing")
                self.gui.write(action.text[start:start+25], interval=.01)
        elif action.kind == "key":
            self.gui.press(action.key)
        elif action.kind != "wait":
            raise ValueError("Unsupported action")
        time.sleep(.4)
