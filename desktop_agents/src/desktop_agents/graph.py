"""Four LLM roles and deterministic tools connected by a bounded LangGraph loop."""

import json
from threading import Event, Lock
from typing import TypedDict
from .models import Plan, Observation, Action, Verdict, Cancelled

# All library instances share the desktop; serialize their access in this process.
_DESKTOP_LOCK = Lock()


class State(TypedDict, total=False):
    task: str
    plan: dict
    observation: str
    action: dict
    verdict: dict
    count: int
    receipt: dict


class DesktopAgent:
    def __init__(self, model, desktop, max_steps=8, on_event=None, launcher=None):
        if not 1 <= max_steps <= 20:
            raise ValueError("max_steps must be 1..20")
        self.model, self.desktop, self.max_steps = model, desktop, max_steps
        self.on_event = on_event or (lambda event: None)
        self.stop = Event()
        self.launcher = launcher

    def cancel(self):
        self.stop.set()

    def _check(self):
        if self.stop.is_set():
            raise Cancelled("Stopped by caller")

    def _emit(self, role, message):
        self.on_event({"role": role, "message": message})

    def _ask(self, role, prompt, schema, frame=None):
        self._check()
        self._emit(role, "Thinking…")
        value = self.model.ask(role, prompt, schema, frame)
        self._check()
        # Validate injected model results too; model output never bypasses contracts.
        return schema.model_validate(value.model_dump() if hasattr(value, "model_dump") else value)

    def build_graph(self):
        from langgraph.graph import START, END, StateGraph

        def planner(s):
            targets = self.launcher.destinations() if self.launcher else {}
            allowed = self.launcher.allowed_apps() if self.launcher else ["notepad", "calculator", "paint"]
            value = self._ask("planner", s["task"] + "\nChoose notepad, calculator or paint for visual tasks. "
                              "For opening Firefox or a VS Code project ONLY, select firefox/vscode and an EXACT "
                              f"configured website alias or a project folder permitted by these rules: {json.dumps(targets)}. "
                              "For a nested project, use its relative folder path under the root. Never invent a destination. "
                              "If no alias matches, ask the user to configure it by failing rather than guessing. "
                              f"Enabled apps: {allowed}. Make a short plan. Keep the goal faithful to the requested task. "
                              "If essential information is missing or the tools cannot do this task, set support_request "
                              "to a specific question for the user rather than inventing information.", Plan)
            if value.support_request:
                raise ValueError("User input needed: " + value.support_request)
            if value.app not in allowed:
                raise ValueError("This app is disabled in Settings")
            self._emit("planner", value.model_dump_json())
            return {"plan": value.model_dump(), "count": 0}

        def launch(s):
            self._check()
            if s["plan"]["app"] in ("firefox", "vscode"):
                if not self.launcher:
                    raise ValueError("Configure a Launcher for browser/project commands")
                receipt = self.launcher.open(s["plan"]["app"], s["plan"]["target"])
                self._check()
                self._emit("tools", receipt["note"])
                return {"receipt": receipt}
            self.desktop.open(s["plan"]["app"])
            self._check()
            self._emit("tools", "Opened " + s["plan"]["app"])
            return {}

        def observer(s):
            self._check()
            frame = self.desktop.capture()
            value = self._ask("observer", f"Task: {s['task']}\nDescribe relevant visible controls and current contents. "
                              f"Window: {frame.title}. Do not claim hidden information.", Observation, frame)
            self._emit("observer", value.summary)
            return {"observation": value.summary}

        def actor(s):
            self._check()
            frame = self.desktop.capture()
            prompt = (f"User task: {s['task']}\nPlan: {json.dumps(s['plan'])}\n"
                      f"Observed: {s['observation']}\nPrevious action: {s.get('action')}\n"
                      f"Verifier feedback: {s.get('verdict')}\n"
                      "Propose ONE next action. Coordinates are fractions 0..1 of this image. "
                      "click, type(printable ASCII), key(one allowed key), wait. Never repeat already typed text. "
                      "Avoid menus, close buttons, file dialogs and settings. Use wait if goal is already visible. "
                      "If blocked or missing user information, set support_request to the exact question needed to continue.")
            value = self._ask("action", prompt, Action, frame)
            self._emit("action", value.model_dump_json())
            if value.support_request:
                raise ValueError("User input needed: " + value.support_request)
            return {"action": value.model_dump()}

        def execute(s):
            self._check()
            self.desktop.execute(Action.model_validate(s["action"]))
            self._check()
            return {"count": s["count"] + 1}

        def verifier(s):
            self._check()
            frame = self.desktop.capture()
            value = self._ask("verifier", f"Original task: {s['task']}\nLast action: {s['action']}\n"
                              "Is the requested result now actually visible? Judge the screenshot, not the plan. "
                              "If incomplete, explain the next correction. Opening an app alone does not prove typing succeeded.", Verdict, frame)
            self._emit("verifier", value.summary)
            return {"verdict": value.model_dump()}

        graph = StateGraph(State)
        for name, node in [("planner", planner), ("launch", launch), ("observer", observer),
                           ("action", actor), ("execute", execute), ("verifier", verifier)]:
            graph.add_node(name, node)
        for left, right in [(START, "planner"), ("planner", "launch"),
                            ("observer", "action"), ("action", "execute"), ("execute", "verifier")]:
            graph.add_edge(left, right)
        graph.add_conditional_edges("launch", lambda s: END if s["plan"]["app"] in
                                    ("firefox", "vscode") else "observer")
        graph.add_conditional_edges("verifier", lambda s: END if s["verdict"]["done"] or
                                    s["count"] >= self.max_steps else "observer")
        return graph.compile()

    def run(self, task):
        if not task.strip() or len(task) > 2000:
            raise ValueError("Task must contain 1..2000 characters")
        if not _DESKTOP_LOCK.acquire(blocking=False):
            raise RuntimeError("Another library run owns the desktop")
        try:
            self._check()
            result = self.build_graph().invoke({"task": task}, {"recursion_limit": 6*self.max_steps + 10})
            result["status"] = ("launch_requested" if result["plan"]["app"] in ("firefox", "vscode") else
                                "complete" if result["verdict"]["done"] else "step_limit")
            self._emit("result", result["status"])
            return result
        finally:
            _DESKTOP_LOCK.release()
