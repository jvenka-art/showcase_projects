"""Configured destinations and fixed argv launching; no screenshot or input tools."""

import json
import os
from pathlib import Path
import subprocess
from urllib.parse import urlsplit
from .models import LaunchRequest

ALL_APPS = ("notepad", "calculator", "paint", "firefox", "vscode", "word", "excel", "powerpoint")


def validate_settings(config):
    apps = config.get("allowed_apps", list(ALL_APPS))
    if not isinstance(apps, list) or any(app not in ALL_APPS for app in apps):
        raise ValueError("Choose supported apps only")
    for key in ("sites", "projects", "executables"):
        mapping = config.get(key, {})
        if not isinstance(mapping, dict) or any(not isinstance(k, str) or not k.strip() or
            not isinstance(v, str) or not v.strip() for k, v in mapping.items()):
            raise ValueError(f"{key} must contain nonempty names and values")
    roots = config.get("project_roots", [])
    if not isinstance(roots, list) or any(not isinstance(r, str) or not r.strip() for r in roots):
        raise ValueError("Project roots must be folder paths")
    domains = config.get("allowed_domains", [])
    if not isinstance(domains, list) or any(not isinstance(d, str) or not d or
            any(c in d for c in '/:@ \\') or d.startswith('.') for d in domains):
        raise ValueError("Enter domain names without schemes, paths or ports")
    for value in config.get("sites", {}).values():
        url = urlsplit(value)
        if url.scheme != "https" or not url.hostname or url.username or url.password or any(c.isspace() for c in value):
            raise ValueError("Websites must be HTTPS URLs without credentials or whitespace")
    return config


def default_config_path():
    if os.environ.get("DESKTOP_AGENTS_CONFIG"):
        return Path(os.environ["DESKTOP_AGENTS_CONFIG"])
    local = Path.cwd() / "desktop-agents.json"
    bundled = Path(__file__).resolve().parents[2] / "launch_config.json"
    return local if local.is_file() or not bundled.is_file() else bundled


class Launcher:
    def __init__(self, config=None, spawn=subprocess.Popen):
        self.config = config or {}
        self.spawn = spawn
        self.base = Path.cwd()

    def allowed_apps(self):
        return self.config.get("allowed_apps", list(ALL_APPS))

    @classmethod
    def from_file(cls, path=None):
        chosen = Path(path) if path else default_config_path()
        if not chosen.is_file():
            if path or os.environ.get("DESKTOP_AGENTS_CONFIG"):
                raise ValueError("Launch configuration file not found")
            return cls()
        config = json.loads(chosen.read_text(encoding="utf-8"))
        if not isinstance(config, dict) or any(not isinstance(config.get(k, {}), dict)
                                              for k in ("sites", "projects", "executables")):
            raise ValueError("Launch configuration sections must be JSON objects")
        if not isinstance(config.get("project_roots", []), list):
            raise ValueError("project_roots must be a list")
        validate_settings(config)
        value = cls(config)
        value.base = chosen.resolve().parent
        return value

    def destinations(self):
        return {"firefox": list(self.config.get("sites", {})),
                "vscode": list(self.config.get("projects", {})),
                "folder_rule": "For vscode, target may also be an existing relative folder path under a project root.",
                "project_roots": [str(root) for root in self._roots()],
                "top_level_folders": [p.name for root in self._roots() if root.is_dir()
                                      for p in sorted(root.iterdir()) if p.is_dir() and not p.name.startswith(".")]}

    def _roots(self):
        roots = []
        for value in self.config.get("project_roots", []):
            path = Path(os.path.expandvars(value)).expanduser()
            roots.append((path if path.is_absolute() else self.base / path).resolve())
        return roots

    def _project(self, target):
        aliases = self.config.get("projects", {})
        matched = [value for key, value in aliases.items() if key.casefold() == target.casefold()]
        if len(matched) > 1:
            raise ValueError("Ambiguous project alias")
        value = matched[0] if matched else target
        path = Path(os.path.expandvars(value)).expanduser()
        roots = self._roots()
        if matched:
            candidates = [path if path.is_absolute() else self.base / path]
        else:
            candidates = [path] if path.is_absolute() else [root / path for root in roots]
        valid = []
        for candidate in candidates:
            resolved = candidate.resolve()
            if resolved.is_dir() and any(resolved.is_relative_to(root) for root in roots):
                valid.append(resolved)
        valid = list(dict.fromkeys(valid))
        if len(valid) != 1:
            raise ValueError("Choose one existing folder inside the configured ChatGPT project root")
        return valid[0]

    def _executable(self, app):
        configured = self.config.get("executables", {}).get(app)
        if configured:
            candidates = [Path(os.path.expandvars(configured)).expanduser()]
            if not candidates[0].is_absolute():
                candidates = [self.base / candidates[0]]
        elif app == "firefox":
            candidates = [Path(os.environ.get(k, "C:/Program Files")) / "Mozilla Firefox/firefox.exe"
                          for k in ("ProgramFiles", "ProgramFiles(x86)")]
        elif app == "vscode":
            candidates = [Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Microsoft VS Code/Code.exe",
                          Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Microsoft VS Code/Code.exe"]
        elif app in ("word", "excel", "powerpoint"):
            name = {"word": "WINWORD.EXE", "excel": "EXCEL.EXE", "powerpoint": "POWERPNT.EXE"}[app]
            candidates = [Path(os.environ.get(k, "C:/Program Files")) / "Microsoft Office" / suffix / name
                          for k in ("ProgramFiles", "ProgramFiles(x86)") for suffix in ("root/Office16", "Office16")]
        else:
            raise ValueError("Unsupported app")
        expected = {"firefox": "firefox.exe", "vscode": "code.exe", "word": "winword.exe",
                    "excel": "excel.exe", "powerpoint": "powerpnt.exe"}[app]
        for candidate in candidates:
            if candidate.name.lower() == expected and candidate.is_file():
                return str(candidate.resolve())
        raise ValueError(f"Set executables.{app} to the installed {expected} path")

    def command(self, request):
        request = LaunchRequest.model_validate(request)
        if request.app not in self.allowed_apps():
            raise ValueError("This app is disabled in Settings")
        if request.app == "firefox":
            mapping = self.config.get("sites", {})
            matches = [value for alias, value in mapping.items() if alias.casefold() == request.target.casefold()]
            if len(matches) != 1 or not isinstance(matches[0], str):
                raise ValueError("Choose an exact configured website alias")
            destination = matches[0]
            url = urlsplit(destination)
            if (url.scheme != "https" or not url.hostname or url.username or url.password or
                    any(c.isspace() or ord(c) < 32 for c in destination)):
                raise ValueError("Sites must be HTTPS URLs without credentials or whitespace")
            domains = self.config.get("allowed_domains")
            if domains is not None and not any(url.hostname.lower() == d.lower() or
                    url.hostname.lower().endswith('.' + d.lower()) for d in domains):
                raise ValueError("This website's domain is disabled in Settings")
            args = ["-new-tab", destination]
        else:
            project = self._project(request.target)
            args = ["--new-window", str(project)]
        return [self._executable(request.app), *args]

    def open(self, app, target):
        command = self.command({"app": app, "target": target})
        self.spawn(command, shell=False)
        return {"status": "launch_requested", "app": app, "target": target,
                "note": "Process launch accepted; destination loading is not verified."}

    def project_file(self, project, relative_file):
        root = self._project(project)
        relative = Path(relative_file)
        if relative.is_absolute():
            raise ValueError("Choose a file relative to the selected project")
        path = (root / relative).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError("Choose an existing file inside the selected project")
        return root, path

    def open_file(self, project, relative_file):
        if "vscode" not in self.allowed_apps():
            raise ValueError("VS Code is disabled in Settings")
        root, path = self.project_file(project, relative_file)
        self.spawn([self._executable("vscode"), "--new-window", str(root), "--goto", str(path)], shell=False)
        return {"status": "launch_requested", "project": str(root), "file": str(path)}

    def open_document(self, app, project, relative_file):
        if app not in ("word", "excel", "powerpoint") or app not in self.allowed_apps():
            raise ValueError("Enable the requested Office app in Settings")
        root, path = self.project_file(project, relative_file)
        suffixes = {"word": {".docx", ".doc"}, "excel": {".xlsx", ".xls"}, "powerpoint": {".pptx", ".ppt"}}
        if path.suffix.lower() not in suffixes[app]:
            raise ValueError("Choose a document for the selected app; macro-enabled files are not supported")
        self.spawn([self._executable(app), str(path)], shell=False)
        return {"status": "launch_requested", "file": str(path)}
