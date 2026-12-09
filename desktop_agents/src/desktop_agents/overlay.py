"""Audio-first player, editable settings and thread-safe request events."""

import json
import queue
import threading
import time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog
from urllib.parse import urlsplit
from .graph import DesktopAgent
from .providers import HostedModel
from .models import Cancelled
from .launching import Launcher, default_config_path, validate_settings, ALL_APPS

BG, CARD, INK, MUTED, ACCENT = "#101823", "#1b2939", "#f6f1e7", "#a6b6c8", "#75e2c2"


class Player:
    def __init__(self, root, config_path=None, model_factory=HostedModel, voice_service=None):
        self.root, self.model_factory = root, model_factory
        if voice_service is None:
            from .voice import listen
            voice_service = listen
        self.voice_service = voice_service
        self.path = Path(config_path) if config_path else default_config_path()
        self.config = Launcher.from_file(self.path).config if self.path.is_file() else {}
        self.events, self.history = queue.Queue(), []
        self.phase, self.agent = "ready", None
        self.generation = 0
        self.pending, self.finish = threading.Event(), threading.Event()
        root.title("Desktop Agents • Voice Player")
        root.geometry("500x610+30+40")
        root.minsize(460, 560)
        root.configure(bg=BG)
        root.attributes("-topmost", True)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=CARD, foreground=MUTED, padding=(18, 10))
        style.map("TNotebook.Tab", background=[("selected", BG)], foreground=[("selected", INK)])
        header = tk.Frame(root, bg=BG)
        header.pack(fill="x", padx=24, pady=(12, 10))
        self.label(header, "DESKTOP AGENTS", 11, ACCENT).pack(anchor="w")
        self.label(header, "Your voice. Your next move.", 18).pack(anchor="w", pady=(4, 0))
        self.tabs = ttk.Notebook(root)
        self.tabs.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        self.player, settings, activity = [tk.Frame(self.tabs, bg=BG) for _ in range(3)]
        tasks = tk.Frame(self.tabs, bg=BG)
        for frame, title in [(self.player, "Player"), (tasks, "Tasks"), (settings, "Settings"), (activity, "Activity")]:
            self.tabs.add(frame, text=title)
        self.build_player()
        self.build_settings(settings)
        self.log = tk.Text(activity, wrap="word", bg=CARD, fg=INK, insertbackground=INK,
                           relief="flat", padx=12, pady=12, state="disabled", font=("Segoe UI", 10))
        self.log.pack(fill="both", expand=True, padx=12, pady=12)
        self.button(activity, "Export trace", self.export, secondary=True).pack(pady=(0, 12))
        from .tasks_pane import TasksPane
        self.tasks_pane = TasksPane(tasks, self)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.reveal_timer = root.after(250, self.reveal)
        self.timer = root.after(50, self.poll)

    @staticmethod
    def label(parent, text, size=10, color=INK):
        return tk.Label(parent, text=text, bg=BG, fg=color, font=("Segoe UI", size), anchor="w")

    @staticmethod
    def button(parent, text, command, secondary=False):
        return tk.Button(parent, text=text, command=command, bg=CARD if secondary else ACCENT,
                         fg=INK if secondary else BG, activebackground="#a0f0d8", relief="flat", bd=0,
                         padx=16, pady=11, cursor="hand2", font=("Segoe UI", 11, "bold"))

    def build_player(self):
        frame = self.player
        self.disc = tk.Canvas(frame, width=200, height=110, bg=BG, highlightthickness=0)
        self.disc.pack()
        for radius, color in [(50, "#26394b"), (45, "#131e2b"), (38, "#26394b"), (32, "#131e2b")]:
            self.disc.create_oval(100-radius, 55-radius, 100+radius, 55+radius, fill=color, outline="")
        self.disc.create_oval(78, 33, 122, 77, fill=ACCENT, outline="")
        self.disc.create_rectangle(97, 41, 103, 58, fill=BG, outline=BG)
        self.disc.create_arc(92, 47, 108, 64, start=180, extent=180, outline=BG, width=3, style="arc")
        self.disc.create_line(100, 64, 100, 69, fill=BG, width=3)
        self.disc.create_line(94, 69, 106, 69, fill=BG, width=3)
        self.time_label = self.label(frame, "00:00 / 00:30", 10, MUTED)
        self.time_label.pack()
        self.record_button = self.button(frame, "Record", self.record_or_finish)
        self.record_button.configure(width=21)
        self.record_button.pack(pady=(8, 6))
        self.status = tk.StringVar(value="Ready when you are")
        tk.Label(frame, textvariable=self.status, bg=BG, fg=INK, wraplength=420,
                 font=("Segoe UI", 10)).pack(padx=16, pady=5)
        self.progress = ttk.Progressbar(frame, maximum=30)
        self.progress.pack(fill="x", padx=28, pady=(2, 8))
        self.label(frame, "YOUR REQUEST", 9, MUTED).pack(anchor="w", padx=24)
        self.talk_to = ttk.Combobox(frame, values=["General request"], state="readonly")
        self.talk_to.set("General request")
        self.talk_to.pack(fill="x", padx=24, pady=(4, 0))
        self.task = tk.Text(frame, height=2, wrap="word", bg=CARD, fg=INK, insertbackground=INK,
                            font=("Segoe UI", 11), relief="flat", padx=12, pady=10)
        self.task.pack(fill="x", padx=24, pady=(6, 10))
        actions = tk.Frame(frame, bg=BG)
        actions.pack(fill="x", padx=24)
        self.send_button = self.button(actions, "Send Request", self.send)
        self.send_button.pack(side="left", fill="x", expand=True)
        self.cancel_button = self.button(actions, "Cancel Request", self.cancel, secondary=True)
        self.cancel_button.pack(side="left", padx=(8, 0))
        self.button(actions, "Save Note", self.save_note, secondary=True).pack(side="left", padx=(8, 0))

    def build_settings(self, parent):
        canvas = tk.Canvas(parent, bg=BG, highlightthickness=0)
        scroll = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        scroll.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        canvas.configure(yscrollcommand=scroll.set)
        body = tk.Frame(canvas, bg=BG)
        item = canvas.create_window(0, 0, window=body, anchor="nw")
        body.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(item, width=e.width))
        def title(text):
            self.label(body, text, 10, MUTED).pack(anchor="w", padx=18, pady=(14, 5))
        def entry(value):
            widget = ttk.Entry(body)
            widget.insert(0, value)
            widget.pack(fill="x", padx=18)
            return widget
        title("AI provider")
        self.provider = ttk.Combobox(body, values=["gemini", "openai"], state="readonly")
        self.provider.set(self.config.get("provider", "gemini"))
        self.provider.pack(fill="x", padx=18)
        tk.Label(body, text="Record sends audio to this provider. No background listening.",
                 bg=BG, fg=MUTED, wraplength=390, justify="left").pack(anchor="w", padx=18, pady=(6, 0))
        title("Model")
        self.model = entry(self.config.get("model", "gemini-flash-latest"))
        self.provider.bind("<<ComboboxSelected>>", lambda _: (self.model.delete(0, "end"), self.model.insert(0,
            "gemini-flash-latest" if self.provider.get() == "gemini" else "gpt-4.1-mini")))
        title("Allowed apps")
        self.apps = {}
        for app in ALL_APPS:
            value = tk.BooleanVar(value=app in self.config.get("allowed_apps", ALL_APPS))
            tk.Checkbutton(body, text=app.title(), variable=value, bg=BG, fg=INK, selectcolor=CARD,
                           activebackground=BG, activeforeground=INK).pack(anchor="w", padx=18)
            self.apps[app] = value
        def mapping(title_text, values):
            title(title_text)
            text = tk.Text(body, height=3, wrap="none", bg=CARD, fg=INK, insertbackground=INK,
                           relief="flat", font=("Segoe UI", 10), padx=8, pady=8)
            text.insert("1.0", "\n".join(f"{k} = {v}" for k, v in values.items()))
            text.pack(fill="x", padx=18)
            return text
        self.sites = mapping("Websites — one name = HTTPS address per line", self.config.get("sites", {}))
        title("Allowed domains — comma separated; includes subdomains")
        self.domains = entry(", ".join(self.config.get("allowed_domains", sorted({urlsplit(u).hostname or ""
                              for u in self.config.get("sites", {}).values()}))))
        title("Project root folders — one per line")
        self.roots = tk.Text(body, height=2, bg=CARD, fg=INK, insertbackground=INK, relief="flat", padx=8, pady=8)
        self.roots.insert("1.0", "\n".join(self.config.get("project_roots", [])))
        self.roots.pack(fill="x", padx=18)
        self.projects = mapping("Project aliases — one name = folder per line", self.config.get("projects", {}))
        title("Firefox executable override (optional)")
        self.firefox = entry(self.config.get("executables", {}).get("firefox", ""))
        title("VS Code executable override (optional)")
        self.vscode = entry(self.config.get("executables", {}).get("vscode", ""))
        title("Spoken feedback")
        self.spoken_feedback = tk.BooleanVar(value=self.config.get("spoken_feedback", True))
        tk.Checkbutton(body, text="Read agent feedback using Windows text-to-speech", variable=self.spoken_feedback,
                       bg=BG, fg=INK, selectcolor=CARD).pack(anchor="w", padx=18)
        ttk.Button(body, text="Test voice", command=self.test_voice).pack(fill="x", padx=18, pady=6)
        title("Scheduled actions when the app is closed")
        ttk.Button(body, text="Enable background runner", command=lambda: self.tasks_pane.background(True)).pack(fill="x", padx=18, pady=4)
        ttk.Button(body, text="Remove background runner", command=lambda: self.tasks_pane.background(False)).pack(fill="x", padx=18, pady=4)
        self.button(body, "Save Settings", self.save_settings).pack(fill="x", padx=18, pady=18)
        self.settings_status = tk.StringVar(value="Applies to the next recording or request.")
        tk.Label(body, textvariable=self.settings_status, bg=BG, fg=MUTED, wraplength=400).pack(padx=18, pady=(0, 18))

    @staticmethod
    def pairs(widget):
        result = {}
        for line in widget.get("1.0", "end").splitlines():
            if not line.strip():
                continue
            key, separator, value = line.partition("=")
            if not separator or not key.strip() or not value.strip() or key.strip().casefold() in [k.casefold() for k in result]:
                raise ValueError("Use unique name = value entries")
            result[key.strip()] = value.strip()
        return result

    def save_settings(self):
        if self.phase != "ready":
            self.settings_status.set("Finish or cancel the active request before saving.")
            return
        try:
            config = {**self.config, "provider": self.provider.get(), "model": self.model.get().strip(),
                "allowed_apps": [app for app, flag in self.apps.items() if flag.get()],
                "sites": self.pairs(self.sites), "projects": self.pairs(self.projects),
                "allowed_domains": [d.strip().lower() for d in self.domains.get().split(",") if d.strip()],
                "project_roots": [r.strip() for r in self.roots.get("1.0", "end").splitlines() if r.strip()],
                "executables": {k: v.get().strip() for k, v in [("firefox", self.firefox), ("vscode", self.vscode)] if v.get().strip()},
                "spoken_feedback": self.spoken_feedback.get()}
            validate_settings(config)
            if not config["model"]:
                raise ValueError("Enter a model name")
            self.path.write_text(json.dumps(config, indent=2), encoding="utf-8")
            self.config = config
            if not config["spoken_feedback"]:
                self.tasks_pane.store.mute_pending()
            self.settings_status.set("Settings saved. Ready for your next request.")
        except (ValueError, OSError) as exc:
            self.settings_status.set(str(exc))

    def busy(self, phase, message):
        self.phase = phase
        self.status.set(message)
        self.send_button.configure(state="normal" if phase == "ready" else "disabled")
        self.record_button.configure(text="Stop Recording" if phase == "recording" else "Record",
            state="normal" if phase in ("ready", "recording", "running") else "disabled",
            bg="#f29b8e" if phase == "recording" else ACCENT)
        self.progress.stop()
        self.progress.configure(mode="determinate" if phase in ("ready", "recording") else "indeterminate")
        if phase in ("running", "transcribing", "cancelling"):
            self.progress.start(20)
        elif phase == "ready":
            self.progress["value"] = 0

    def begin(self):
        self.generation += 1
        self.pending, self.finish = threading.Event(), threading.Event()
        self.agent = None

    def record_or_finish(self):
        if self.phase == "recording":
            self.finish.set()
            self.busy("transcribing", "Turning your voice into a request…")
            return
        if self.phase == "running":
            self.cancel()  # Stop further actions before accepting a spoken change.
            self.phase = "ready"
        if self.phase != "ready":
            return
        self.begin()
        self.started = time.monotonic()
        self.busy("recording", "Listening… press Stop Recording when you're done")
        config, pending, finish, generation = dict(self.config), self.pending, self.finish, self.generation
        def post(role, message):
            self.events.put({"role": role, "message": message, "generation": generation})
        def work():
            try:
                model = self.model_factory(config.get("provider", "gemini"), config.get("model", "gemini-flash-latest"))
                text = self.voice_service(model, pending, finish=finish,
                    on_transcribing=lambda: post("phase", "transcribing"))
                post("transcript", text)
                post("finished", "Review your request, then press Send Request")
            except Cancelled:
                post("finished", "Request cancelled")
            except Exception as exc:
                post("finished", f"Voice input failed ({type(exc).__name__}). Check microphone and model access.")
        threading.Thread(target=work, daemon=True).start()

    def send(self):
        if self.phase != "ready":
            return
        if self.tasks_pane.running:
            self.status.set("The previous operation is still stopping. Your new request is retained.")
            return
        text = self.task.get("1.0", "end").strip()
        if not text:
            self.status.set("Record a request or type one below")
            return
        self.begin()
        self.busy("running", "Working on your request…")
        self.append({"role": "user", "message": text})
        pending, config, generation = self.pending, dict(self.config), self.generation
        task_id = getattr(self.tasks_pane, "target_map", {}).get(self.talk_to.get())
        def post(role, message):
            self.events.put({"role": role, "message": message, "generation": generation})
        def work():
            try:
                if task_id:
                    from .owner_chat import talk_to_owner
                    def check():
                        if pending.is_set():
                            raise Cancelled()
                    reply = talk_to_owner(self.tasks_pane.store, task_id, text,
                        self.model_factory(config.get("provider", "gemini"), config.get("model", "gemini-flash-latest")), check)
                    self.tasks_pane.store.notify(task_id, reply["owner"], reply["message"],
                                                "pending" if config.get("spoken_feedback", True) else "silent")
                    post("finished", reply["message"])
                    if reply["action"] == "run_job":
                        post("owner_run", task_id)
                    return
                from .windows import WindowsDesktop
                launcher = Launcher(config)
                launcher.base = self.path.resolve().parent
                agent = DesktopAgent(self.model_factory(config.get("provider", "gemini"), config.get("model", "gemini-flash-latest")),
                                     WindowsDesktop(), launcher=launcher, on_event=self.events.put)
                self.agent = agent
                if pending.is_set():
                    agent.cancel()
                result = agent.run(text)
                message = "Launch requested" if result["status"] == "launch_requested" else result["status"].replace("_", " ").capitalize()
                post("finished", message)
            except Cancelled:
                post("finished", "Request cancelled")
            except Exception as exc:
                message = str(exc) if isinstance(exc, ValueError) else f"Request failed ({type(exc).__name__}). Check Settings and app focus."
                post("finished", message)
        threading.Thread(target=work, daemon=True).start()

    def cancel(self):
        if self.phase == "ready":
            return
        self.pending.set()
        if self.tasks_pane.running:
            self.tasks_pane.cancel()
        if self.agent:
            self.agent.cancel()
        self.busy("cancelling", "Cancelling… waiting for the current operation to return")

    def append(self, event):
        self.history.append(event)
        self.log.configure(state="normal")
        label = "Assistant" if event["role"] in ("planner", "observer", "action", "verifier", "owner", "tools") else event["role"]
        self.log.insert("end", f"{label}: {event['message']}\n\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def poll(self):
        while not self.events.empty():
            event = self.events.get_nowait()
            if "generation" in event and event["generation"] != self.generation:
                continue
            cancelled = self.pending.is_set()
            if event["role"] == "shell" and hasattr(self, "shell"):
                self.shell.handle(event["message"])
            elif event["role"] == "owner_run" and not cancelled:
                self.tasks_pane.start(self.tasks_pane.store.get_task(event["message"]))
            elif event["role"] == "task_finished":
                self.tasks_pane.running = None
                self.tasks_pane.refresh()
                self.tasks_pane.show_history()
            elif event["role"] == "phase":
                if not cancelled:
                    self.busy("transcribing", "Turning your voice into a request…")
            elif event["role"] == "transcript":
                if not cancelled:
                    self.task.delete("1.0", "end")
                    self.task.insert("1.0", event["message"])
                    self.append(event)
                    if hasattr(self, "shell"):
                        self.shell.show_panel()
            elif event["role"] == "finished":
                message = "Request cancelled" if cancelled else event["message"]
                self.busy("ready", message)
                self.append({"role": "finished", "message": message})
            else:
                self.append(event)
        if self.phase == "recording":
            elapsed = min(30, time.monotonic() - self.started)
            self.time_label.configure(text=f"00:{int(elapsed):02d} / 00:30")
            self.progress["value"] = elapsed
        self.tasks_pane.tick()
        if hasattr(self, "shell"):
            self.shell.draw()
        self.timer = self.root.after(50, self.poll)

    def export(self):
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".json", filetypes=[("JSON trace", "*.json")])
        if path:
            Path(path).write_text(json.dumps(self.history, indent=2), encoding="utf-8")

    def reveal(self):
        if hasattr(self, "shell") and self.shell.compact_mode:
            self.root.withdraw()
            return
        self.root.state("normal")
        self.root.deiconify()
        self.root.lift()

    def close(self):
        self.cancel()
        self.root.after_cancel(self.timer)
        self.root.after_cancel(self.reveal_timer)
        self.root.destroy()

    def save_note(self):
        text = self.task.get("1.0", "end").strip()
        if text:
            self.tasks_pane.store.notify(None, "Note", text, "note")
            self.status.set("Note saved locally. No action was run.")
            self.tasks_pane.refresh()

    def test_voice(self):
        self.tasks_pane.store.notify(None, "Desktop Agents", "Your spoken feedback is ready.")
        self.status.set("Voice test queued. Spoken feedback must be enabled.")


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--panel", action="store_true", help="Open the full panel instead of the compact control")
    args = parser.parse_args()
    root = tk.Tk()
    player = Player(root)
    from .compact import CompactShell
    CompactShell(player, compact=not args.panel)
    from .feedback import Feedback
    from .background import interactive_available
    player.feedback_service = Feedback(player.tasks_pane.store,
        enabled=lambda: player.config.get("spoken_feedback", True) and interactive_available())
    player.feedback_service.start()
    root.mainloop()


if __name__ == "__main__":
    main()
