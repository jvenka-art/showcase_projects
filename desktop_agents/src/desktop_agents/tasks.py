"""Saved task and agent definitions, atomic claims and durable run history."""

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sqlite3
from uuid import uuid4
from zoneinfo import ZoneInfo
from pydantic import BaseModel, Field, model_validator
from typing import Literal


def utc_now():
    return datetime.now(timezone.utc)


class AgentProfile(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex)
    name: str = Field(min_length=1, max_length=80)
    role: Literal["owner", "planner", "observer", "action", "verifier", "reviewer"] = "owner"
    instructions: str = Field(default="", max_length=2000)
    provider: Literal["default", "gemini", "openai"] = "default"
    model: str = Field(default="", max_length=100)


class TaskDefinition(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex)
    title: str = Field(min_length=1, max_length=120)
    kind: Literal["app", "file_check", "file_review", "document", "screen_monitor"] = "app"
    instruction: str = Field(min_length=1, max_length=2000)
    app: Literal["notepad", "calculator", "paint", "firefox", "vscode", "word", "excel", "powerpoint"] = "vscode"
    project: str = Field(default="", max_length=250)
    file: str = Field(default="", max_length=500)
    agents: list[str] = Field(min_length=1)
    schedule: Literal["manual", "daily", "interval"] = "manual"
    interval_seconds: int = Field(default=60, ge=15, le=3600)
    notify: bool = True
    region: list[int] = Field(default_factory=list)
    window_title: str = ""
    window_process: str = ""
    condition_mode: Literal["condition", "below", "above", "changed"] = "condition"
    threshold: float | None = Field(default=None, allow_inf_nan=False)
    time: str = "09:00"
    timezone: str = "Asia/Calcutta"
    enabled: bool = False
    next_run: str | None = None

    @model_validator(mode="after")
    def valid(self):
        if not self.title.strip() or not self.instruction.strip():
            raise ValueError("Enter a task name and instruction")
        parsed = datetime.strptime(self.time, "%H:%M")
        if parsed.strftime("%H:%M") != self.time:
            raise ValueError("Use HH:MM for the daily time")
        ZoneInfo(self.timezone)
        if len(self.agents) != len(set(self.agents)):
            raise ValueError("Assign each agent only once")
        if self.kind in ("file_check", "file_review") and (self.app != "vscode" or not self.project.strip() or not self.file.strip()):
            raise ValueError("File tasks need VS Code, a project and a relative file path")
        if self.kind == "document" and (self.app not in ("word", "excel", "powerpoint") or not self.project or not self.file):
            raise ValueError("Choose an Office app, project folder and document path")
        if self.kind == "screen_monitor":
            if len(self.region) != 4 or min(self.region[:2]) < 0 or min(self.region[2:]) <= 0 or not self.window_process:
                raise ValueError("Select the visible screen region to watch")
            if self.condition_mode in ("below", "above") and self.threshold is None:
                raise ValueError("Enter the numeric alert threshold")
            if self.schedule != "interval":
                raise ValueError("Screen watches use an interval schedule")
        return self


def next_daily(task, now):
    local = now.astimezone(ZoneInfo(task.timezone))
    hour, minute = map(int, task.time.split(":"))
    candidate = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if candidate <= local:
        candidate += timedelta(days=1)
    return candidate.astimezone(timezone.utc).isoformat()


class TaskStore:
    def __init__(self, path, clock=utc_now):
        self.path, self.clock = Path(path), clock
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS definitions (id TEXT PRIMARY KEY, kind TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, task_id TEXT NOT NULL,
                    started TEXT NOT NULL, ended TEXT, status TEXT NOT NULL, snapshot TEXT NOT NULL, result TEXT);
                CREATE UNIQUE INDEX IF NOT EXISTS one_running_task ON runs(task_id) WHERE status='running';
                CREATE UNIQUE INDEX IF NOT EXISTS one_runner ON runs(status) WHERE status='running';
                CREATE TABLE IF NOT EXISTS notices (id INTEGER PRIMARY KEY AUTOINCREMENT, task_id TEXT,
                    title TEXT NOT NULL, message TEXT NOT NULL, created TEXT NOT NULL,
                    delivery TEXT NOT NULL DEFAULT 'pending');
            """)

    def recover_interrupted(self):
        """Only recover dead owners; another live app instance keeps its claim."""
        import psutil
        with self.connect() as db:
            for row in db.execute("SELECT id,task_id,snapshot FROM runs WHERE status='running'").fetchall():
                owner = json.loads(row["snapshot"]).get("owner", {})
                try:
                    alive = psutil.Process(owner.get("pid", -1)).create_time() == owner.get("created")
                except (psutil.Error, ValueError):
                    alive = False
                if not alive:
                    db.execute("UPDATE runs SET status='interrupted',ended=?,result=? WHERE id=?",
                        (self.clock().isoformat(), json.dumps({"message": "Previous process ended before recording an outcome"}), row["id"]))
                    saved = db.execute("SELECT payload FROM definitions WHERE id=?", (row["task_id"],)).fetchone()
                    if saved:
                        task = TaskDefinition.model_validate_json(saved[0])
                        task.enabled, task.next_run = False, None
                        db.execute("UPDATE definitions SET payload=? WHERE id=?", (task.model_dump_json(), task.id))

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def profiles(self):
        with self.connect() as db:
            return [AgentProfile.model_validate_json(r[0]) for r in db.execute(
                "SELECT payload FROM definitions WHERE kind='agent' ORDER BY rowid")]

    def save_profile(self, profile):
        profile = AgentProfile.model_validate(profile)
        if not profile.name.strip():
            raise ValueError("Enter an agent name")
        if profile.role == "owner" and any(p.role == "owner" and p.id != profile.id and
                p.name.casefold() == profile.name.casefold() for p in self.profiles()):
            raise ValueError("Choose a unique agent name")
        old = next((p for p in self.profiles() if p.id == profile.id), None)
        if old and old.role != profile.role and any(profile.id in t.agents for t in self.tasks()):
            raise ValueError("Create a new agent to change the role of an assigned profile")
        with self.connect() as db:
            db.execute("INSERT INTO definitions VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload",
                       (profile.id, "agent", profile.model_dump_json()))
        return profile

    def owners(self):
        return [p for p in self.profiles() if p.role == "owner"]

    def migrate_owners(self):
        """Keep historical role records; replace visible task assignments with owners."""
        if not self.owners():
            self.save_profile(AgentProfile(name="My Assistant"))
        known = {p.id: p for p in self.profiles()}
        for task in self.tasks():
            assigned = [known[i] for i in task.agents if i in known]
            if len(assigned) == 1 and assigned[0].role == "owner":
                continue
            owner = self.save_profile(AgentProfile(name=f"{task.title} Assistant {task.id[:4]}",
                instructions="\n".join(p.instructions for p in assigned if p.instructions)))
            task.agents = [owner.id]
            try:
                self.save_task(task)
            except ValueError:
                pass  # An in-flight legacy run keeps its immutable assignment snapshot.

    def pause_watches(self):
        for task in self.tasks():
            if task.kind == "screen_monitor" and task.enabled:
                task.enabled, task.next_run = False, None
                with self.connect() as db:
                    db.execute("UPDATE definitions SET payload=? WHERE id=?", (task.model_dump_json(), task.id))

    def pause_task(self, task_id):
        with self.connect() as db:
            row = db.execute("SELECT payload FROM definitions WHERE id=? AND kind='task'", (task_id,)).fetchone()
            if row:
                task = TaskDefinition.model_validate_json(row[0])
                task.enabled, task.next_run = False, None
                db.execute("UPDATE definitions SET payload=? WHERE id=?", (task.model_dump_json(), task.id))

    def tasks(self):
        with self.connect() as db:
            return [TaskDefinition.model_validate_json(r[0]) for r in db.execute(
                "SELECT payload FROM definitions WHERE kind='task' ORDER BY rowid")]

    def get_task(self, task_id):
        return next(t for t in self.tasks() if t.id == task_id)

    def save_task(self, task):
        task = TaskDefinition.model_validate(task).model_copy(deep=True)
        profiles = {p.id: p for p in self.profiles()}
        if any(i not in profiles for i in task.agents):
            raise ValueError("Choose saved agents")
        roles = [profiles[i].role for i in task.agents]
        if len(roles) == 1 and roles[0] == "owner":
            pass
        elif task.kind == "app":
            required = {"planner"} if task.app in ("firefox", "vscode") else {"planner", "observer", "action", "verifier"}
            if set(roles) != required or len(roles) != len(required):
                raise ValueError("Assign one of each required role: " + ", ".join(sorted(required)))
        elif task.kind == "file_review" and any(role != "reviewer" for role in roles):
            raise ValueError("Assign reviewer agents to a file review")
        elif task.kind == "file_check" and len(roles) != 1:
            raise ValueError("Assign one agent to own a deterministic file check")
        task.next_run = (next_daily(task, self.clock()) if task.schedule == "daily" and task.enabled else
                         self.clock().isoformat() if task.schedule == "interval" and task.enabled else None)
        with self.connect() as db:
            if db.execute("SELECT 1 FROM runs WHERE task_id=? AND status='running'", (task.id,)).fetchone():
                raise ValueError("Wait for this task's run to finish before editing")
            previous = db.execute("SELECT payload FROM definitions WHERE id=? AND kind='task'", (task.id,)).fetchone()
            if previous and task.kind == "screen_monitor":
                old = TaskDefinition.model_validate_json(previous[0])
                fields = ("instruction", "app", "region", "window_title", "window_process", "condition_mode", "threshold")
                if (task.enabled and not old.enabled) or any(getattr(old, key) != getattr(task, key) for key in fields):
                    db.execute("DELETE FROM definitions WHERE id=? AND kind='watch'", ("watch:" + task.id,))
            db.execute("INSERT INTO definitions VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload",
                       (task.id, "task", task.model_dump_json()))
        return task

    def due(self):
        now = self.clock()
        return [t for t in self.tasks() if t.enabled and t.schedule in ("daily", "interval") and t.next_run
                and datetime.fromisoformat(t.next_run) <= now]

    def claim(self, task_id, scheduled=False):
        """Claim before starting work; schedule advances once, even on failure."""
        run_id = uuid4().hex
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT payload FROM definitions WHERE id=? AND kind='task'", (task_id,)).fetchone()
            if not row:
                raise ValueError("Task no longer exists")
            task = TaskDefinition.model_validate_json(row[0])
            now = self.clock()
            if scheduled and (not task.enabled or not task.next_run or datetime.fromisoformat(task.next_run) > now):
                return None
            profiles = {r[0]: AgentProfile.model_validate_json(r[1]).model_dump() for r in
                        db.execute("SELECT id,payload FROM definitions WHERE kind='agent'")}
            import psutil
            snapshot = {"task": task.model_dump(), "agents": [profiles[i] for i in task.agents],
                        "owner": {"pid": os.getpid(), "created": psutil.Process().create_time()}}
            try:
                db.execute("INSERT INTO runs VALUES (?,?,?,?,?,?,?)",
                    (run_id, task.id, now.isoformat(), None, "running", json.dumps(snapshot), None))
            except sqlite3.IntegrityError:
                return None
            if task.enabled and task.schedule in ("daily", "interval"):
                task.next_run = next_daily(task, now) if task.schedule == "daily" else (now + timedelta(seconds=task.interval_seconds)).isoformat()
                db.execute("UPDATE definitions SET payload=? WHERE id=?", (task.model_dump_json(), task.id))
        return run_id, snapshot

    def finish(self, run_id, status, result):
        if status not in ("complete", "reviewed", "launch_requested", "step_limit", "failed", "cancelled", "interrupted", "needs_support", "watching", "waiting", "alert"):
            raise ValueError("Unknown run outcome")
        with self.connect() as db:
            db.execute("DELETE FROM definitions WHERE id=? AND kind='cancel'", ("cancel:" + run_id,))
            db.execute("UPDATE runs SET ended=?,status=?,result=? WHERE id=? AND status='running'",
                       (self.clock().isoformat(), status, json.dumps(result), run_id))
            if status == "needs_support":
                row = db.execute("SELECT task_id FROM runs WHERE id=?", (run_id,)).fetchone()
                data = db.execute("SELECT payload FROM definitions WHERE id=?", (row[0],)).fetchone()
                task = TaskDefinition.model_validate_json(data[0])
                task.enabled, task.next_run = False, None
                db.execute("UPDATE definitions SET payload=? WHERE id=?", (task.model_dump_json(), task.id))

    def request_cancel(self, task_id):
        with self.connect() as db:
            row = db.execute("SELECT id FROM runs WHERE task_id=? AND status='running'", (task_id,)).fetchone()
            if not row:
                return False
            db.execute("INSERT OR REPLACE INTO definitions VALUES (?,?,?)", ("cancel:" + row[0], "cancel", "true"))
        return True

    def cancel_requested(self, run_id):
        with self.connect() as db:
            return db.execute("SELECT 1 FROM definitions WHERE id=? AND kind='cancel'", ("cancel:" + run_id,)).fetchone() is not None

    def history(self, task_id=None):
        with self.connect() as db:
            query, args = ("SELECT * FROM runs WHERE task_id=? ORDER BY started DESC,rowid DESC LIMIT 100", (task_id,)) if task_id else (
                "SELECT * FROM runs ORDER BY started DESC,rowid DESC LIMIT 100", ())
            return [{**dict(r), "snapshot": json.loads(r["snapshot"]),
                     "result": json.loads(r["result"]) if r["result"] else None} for r in db.execute(query, args)]

    def watch_state(self, task_id, state=None):
        key = "watch:" + task_id
        with self.connect() as db:
            if state is not None:
                db.execute("INSERT OR REPLACE INTO definitions VALUES (?,?,?)", (key, "watch", json.dumps(state)))
            row = db.execute("SELECT payload FROM definitions WHERE id=?", (key,)).fetchone()
            return json.loads(row[0]) if row else {}

    def notify(self, task_id, title, message, delivery="pending"):
        with self.connect() as db:
            db.execute("INSERT INTO notices(task_id,title,message,created,delivery) VALUES (?,?,?,?,?)",
                       (task_id, title, message[:2000], self.clock().isoformat(), delivery))

    def notices(self):
        with self.connect() as db:
            return [dict(r) for r in db.execute("SELECT * FROM notices ORDER BY id DESC LIMIT 100")]

    def claim_notice(self):
        with self.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT * FROM notices WHERE delivery='pending' ORDER BY id LIMIT 1").fetchone()
            if row:
                db.execute("UPDATE notices SET delivery='speaking' WHERE id=?", (row["id"],))
                return dict(row)

    def finish_notice(self, notice_id, delivery):
        with self.connect() as db:
            db.execute("UPDATE notices SET delivery=? WHERE id=?", (delivery, notice_id))

    def mute_pending(self):
        with self.connect() as db:
            db.execute("UPDATE notices SET delivery='silent' WHERE delivery='pending'")
