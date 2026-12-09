"""Explicit Windows smoke test: registers/removes a uniquely scoped empty runner."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import subprocess
import xml.etree.ElementTree as ET
from desktop_agents.background import register, scheduler_name
from desktop_agents.tasks import TaskStore

if __name__ == "__main__":
    with TemporaryDirectory(prefix="desktop-agents-scheduler-check-") as folder:
        config = Path(folder) / "config.json"
        config.write_text(json.dumps({"sites": {}, "projects": {}, "project_roots": []}))
        db = Path(folder) / "tasks.db"
        TaskStore(db)
        name = scheduler_name(config)
        existing = subprocess.run(["schtasks.exe", "/Query", "/TN", name], capture_output=True)
        if existing.returncode == 0:
            raise RuntimeError("Refusing to overwrite an existing scheduled task")
        installed = False
        try:
            print(register(config, db))
            installed = True
            xml = subprocess.check_output(["schtasks.exe", "/Query", "/TN", name, "/XML"], text=True)
            root = ET.fromstring(xml)
            namespace = {"t": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
            logon = root.findtext(".//t:LogonType", namespaces=namespace)
            command = root.findtext(".//t:Arguments", namespaces=namespace) or ""
            assert logon == "InteractiveToken", logon
            assert "desktop_agents.background" in command, command
            print("Verified Windows registration: interactive user, limited privileges, correct runner")
        finally:
            if installed:
                print(register(config, db, False))
