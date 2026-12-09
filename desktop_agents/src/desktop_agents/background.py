"""One due-task sweep and optional per-user Windows Task Scheduler registration."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from tempfile import TemporaryDirectory
import xml.etree.ElementTree as ET
from .launching import Launcher
from .tasks import TaskStore
from .task_runner import TaskRunner


def scheduler_name(config_path):
    suffix = hashlib.sha256(str(Path(config_path).resolve()).lower().encode()).hexdigest()[:12]
    return f"DesktopAgents-{suffix}"


def scheduler_xml(config_path, db_path, user):
    if os.name != "nt":
        raise OSError("Background registration requires Windows Task Scheduler")
    executable = str(Path(sys.executable).with_name("pythonw.exe"))
    if not Path(executable).is_file():
        executable = sys.executable
    arguments = subprocess.list2cmdline(["-m", "desktop_agents.background", "--config",
                                      str(Path(config_path).resolve()), "--db", str(Path(db_path).resolve())])
    task = ET.Element("Task", version="1.4", xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task")
    def add(parent, name, text=None):
        node = ET.SubElement(parent, name)
        node.text = text
        return node
    trigger = add(add(task, "Triggers"), "TimeTrigger")
    repeat = add(trigger, "Repetition")
    add(repeat, "Interval", "PT1M")
    add(repeat, "StopAtDurationEnd", "false")
    add(trigger, "StartBoundary", (datetime.now(timezone.utc) + timedelta(minutes=1)).isoformat(timespec="seconds"))
    add(trigger, "Enabled", "true")
    principal = ET.SubElement(add(task, "Principals"), "Principal", id="CurrentUser")
    add(principal, "UserId", user)
    add(principal, "LogonType", "InteractiveToken")
    add(principal, "RunLevel", "LeastPrivilege")
    settings = add(task, "Settings")
    for name, value in [("MultipleInstancesPolicy", "IgnoreNew"), ("DisallowStartIfOnBatteries", "false"),
                        ("StopIfGoingOnBatteries", "false"), ("StartWhenAvailable", "true"),
                        ("Enabled", "true"), ("ExecutionTimeLimit", "PT30M")]:
        add(settings, name, value)
    action = add(ET.SubElement(task, "Actions", Context="CurrentUser"), "Exec")
    add(action, "Command", executable)
    add(action, "Arguments", arguments)
    add(action, "WorkingDirectory", str(Path(config_path).resolve().parent))
    return ET.tostring(task, encoding="unicode")


def scheduler_command(config_path, db_path, install=True, xml_path=None):
    name = scheduler_name(config_path)
    if install:
        if not xml_path:
            raise ValueError("Supply the generated Windows task XML path")
        return ["schtasks.exe", "/Create", "/TN", name, "/XML", str(xml_path), "/F"]
    return ["schtasks.exe", "/Delete", "/TN", name, "/F"]


def register(config_path, db_path, install=True):
    with TemporaryDirectory(prefix="desktop-agents-register-") as folder:
        xml_path = Path(folder) / "runner.xml"
        if install:
            user = subprocess.check_output(["whoami.exe"], text=True, creationflags=subprocess.CREATE_NO_WINDOW).strip()
            xml_path.write_text(scheduler_xml(config_path, db_path, user), encoding="utf-16")
        result = subprocess.run(scheduler_command(config_path, db_path, install, xml_path), shell=False,
                                capture_output=True, text=True, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:
        detail = (result.stderr or result.stdout).strip()[:1000]
        raise RuntimeError("Windows Task Scheduler rejected the request: " + detail)
    return "Background runner enabled" if install else "Background runner removed"


def sweep(config_path, db_path, runner_factory=TaskRunner):
    if not interactive_available() or overlay_running():
        return
    launcher = Launcher.from_file(config_path)
    store = TaskStore(db_path)
    store.recover_interrupted()
    for task in store.due():
        if task.kind != "screen_monitor":  # Watches require explicit start in the active/tray app.
            runner_factory(store, launcher, launcher.config).run(task.id, scheduled=True)


def overlay_running():
    import psutil
    for process in psutil.process_iter(["cmdline"]):
        args = process.info["cmdline"] or []
        if any(args[i:i+2] == ["-m", "desktop_agents.overlay"] for i in range(len(args)-1)):
            return True
    return False


def interactive_available():
    """Wait for the user's ordinary desktop; never unlock or switch desktops."""
    if os.name != "nt":
        return False
    import ctypes
    from ctypes import wintypes
    user = ctypes.WinDLL("user32", use_last_error=True)
    user.OpenInputDesktop.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    user.OpenInputDesktop.restype = wintypes.HANDLE
    user.GetUserObjectInformationW.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID,
                                              wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
    user.CloseDesktop.argtypes = [wintypes.HANDLE]
    desktop = user.OpenInputDesktop(0, False, 1)
    if not desktop:
        return False
    try:
        name, length = ctypes.create_unicode_buffer(256), wintypes.DWORD()
        return bool(user.GetUserObjectInformationW(desktop, 2, name, ctypes.sizeof(name), ctypes.byref(length))) and name.value.lower() == "default"
    finally:
        user.CloseDesktop(desktop)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True)
    parser.add_argument("--db", required=True)
    args = parser.parse_args()
    try:
        sweep(args.config, args.db)
        if interactive_available() and not overlay_running():
            from .feedback import Feedback
            config = Launcher.from_file(args.config).config
            feedback = Feedback(TaskStore(args.db), enabled=lambda: config.get("spoken_feedback", True))
            for _ in range(5):
                if not feedback.deliver_one():
                    break
    except Exception as exc:
        # Never write provider request strings, file contents or credentials here.
        output = Path(args.db).parent / "background-status.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps({"status": "needs_support", "error_type": type(exc).__name__}), encoding="utf-8")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
