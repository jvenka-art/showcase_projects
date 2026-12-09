"""One owner per job: schedules, explicit screen watches and retained feedback."""

from datetime import datetime
import json
import threading
import time
from zoneinfo import ZoneInfo
import tkinter as tk
from tkinter import ttk
from .tasks import TaskStore, AgentProfile, TaskDefinition
from .task_runner import TaskRunner
from .launching import Launcher, ALL_APPS

KINDS = {"App action": "app", "Open document": "document", "Watch screen": "screen_monitor",
         "Check file": "file_check", "Review code": "file_review"}
MODES = {"Condition is met": "condition", "Value falls below": "below", "Value rises above": "above", "Value changes": "changed"}


class TasksPane:
    def __init__(self, parent, player):
        self.player, self.bg, self.ink = player, "#101823", "#f6f1e7"
        self.store = TaskStore(player.path.parent / "outputs" / "tasks.db")
        self.store.recover_interrupted()
        self.store.migrate_owners()
        self.store.pause_watches()  # Explicit start after a fresh app launch.
        self.running = None
        self.task_id = self.agent_id = None
        self.next_poll = self.refresh_at = 0
        self.binding = {}
        self.message = tk.StringVar(value="One agent owns each job. Screen watches start only when you press Start.")
        tk.Label(parent, textvariable=self.message, bg=self.bg, fg="#a6b6c8", wraplength=420,
                 justify="left").pack(fill="x", padx=14, pady=10)
        self.tabs = ttk.Notebook(parent)
        self.tabs.pack(fill="both", expand=True, padx=6, pady=6)
        jobs, editor, agents, feedback = [tk.Frame(self.tabs, bg=self.bg) for _ in range(4)]
        for frame, name in [(jobs, "Jobs"), (editor, "Edit"), (agents, "Agents"), (feedback, "Feedback")]:
            self.tabs.add(frame, text=name)
        style = ttk.Style(parent)
        style.configure("Tasks.Treeview", background="#1b2939", foreground=self.ink, fieldbackground="#1b2939", rowheight=26)
        style.configure("Tasks.Treeview.Heading", background="#26394b", foreground=self.ink)
        self.table = ttk.Treeview(jobs, columns=("owner", "status", "next"), show="tree headings", height=4, style="Tasks.Treeview")
        for column, title, width in [("#0", "Job", 145), ("owner", "Agent", 110), ("status", "Status", 95), ("next", "Next", 95)]:
            self.table.heading(column, text=title)
            self.table.column(column, width=width, minwidth=55)
        self.table.pack(fill="x", padx=8)
        bar = ttk.Scrollbar(jobs, orient="horizontal", command=self.table.xview)
        self.table.configure(xscrollcommand=bar.set)
        bar.pack(fill="x", padx=8)
        self.table.bind("<<TreeviewSelect>>", self.show_history)
        controls = tk.Frame(jobs, bg=self.bg)
        controls.pack(fill="x", padx=8, pady=8)
        for i, (label, fn) in enumerate([("New", self.new_task), ("Edit", self.edit_task), ("Start / Pause", self.toggle),
                                        ("Run once", self.run_selected), ("Cancel Request", self.cancel)]):
            ttk.Button(controls, text=label, command=fn, width=15).grid(row=i//3, column=i%3, padx=2, pady=2)
        self.results = self.textbox(jobs, height=7)
        self.results.configure(state="disabled")
        body = self.scrolling(editor)
        self.title = self.field(body, "Job name")
        self.kind = self.choice(body, "What should your agent do?", list(KINDS))
        self.kind.bind("<<ComboboxSelected>>", lambda _: self.mode())
        self.owner = self.choice(body, "Agent owner", [])
        self.app = self.choice(body, "App", list(ALL_APPS))
        self.instruction = self.text(body, "Instruction / event to watch for", 3)
        self.target_group = tk.Frame(body, bg=self.bg)
        self.target_group.pack(fill="x")
        self.project = self.field(self.target_group, "Project / document folder")
        self.file = self.field(self.target_group, "File inside that folder")
        self.watch_group = tk.Frame(body, bg=self.bg)
        self.region_label = tk.StringVar(value="No region selected")
        ttk.Button(self.watch_group, text="Select screen region", command=self.pick_region).pack(fill="x", padx=10, pady=8)
        tk.Label(self.watch_group, textvariable=self.region_label, bg=self.bg, fg=self.ink, wraplength=400).pack(padx=10)
        self.window_title = self.field(self.watch_group, "Window title contains")
        self.condition = self.choice(self.watch_group, "Notify me when", list(MODES))
        self.threshold = self.field(self.watch_group, "Threshold (for above/below)")
        self.interval = self.field(self.watch_group, "Check every (seconds, minimum 15)", "60")
        self.label(self.watch_group, "Only the selected visible region goes to your AI provider.\nAn alert is checked again before it is announced.").pack(padx=10, pady=8)
        self.schedule_group = tk.Frame(body, bg=self.bg)
        self.schedule_group.pack(fill="x")
        self.schedule = self.choice(self.schedule_group, "Schedule", ["manual", "daily"])
        self.time = self.field(self.schedule_group, "Time (HH:MM)", "08:00")
        self.timezone = self.field(self.schedule_group, "Timezone", "Asia/Calcutta")
        self.notify = tk.BooleanVar(value=True)
        tk.Checkbutton(body, text="Notify me with spoken feedback", variable=self.notify, bg=self.bg,
                       fg=self.ink, selectcolor="#1b2939").pack(anchor="w", padx=10, pady=8)
        ttk.Button(body, text="Use request from Player", command=self.use_request).pack(fill="x", padx=10, pady=4)
        ttk.Button(body, text="Save job", command=self.save_task).pack(fill="x", padx=10, pady=10)
        self.label(body, "Save does not start a job. Use Start / Pause in Jobs.").pack(padx=10, pady=8)
        agent_body = self.scrolling(agents)
        self.agent_list = tk.Listbox(agent_body, height=5, exportselection=False, bg="#1b2939", fg=self.ink)
        self.agent_list.pack(fill="x", padx=10, pady=8)
        self.agent_list.bind("<<ListboxSelect>>", self.edit_agent)
        self.agent_name = self.field(agent_body, "Agent name")
        self.agent_instructions = self.text(agent_body, "What should this agent handle?", 4)
        self.label(agent_body, "Each agent plans, acts and checks results internally.\nModel and voice settings are in Settings.").pack(padx=10, pady=10)
        ttk.Button(agent_body, text="New agent", command=self.new_agent).pack(fill="x", padx=10, pady=4)
        ttk.Button(agent_body, text="Save agent", command=self.save_agent).pack(fill="x", padx=10, pady=4)
        self.feedback = self.textbox(feedback, 14)
        self.feedback.configure(state="disabled")
        self.mode()
        self.refresh()

    def label(self, parent, text):
        return tk.Label(parent, text=text, bg=self.bg, fg=self.ink, justify="left", wraplength=400)

    def textbox(self, parent, height):
        widget = tk.Text(parent, height=height, bg="#1b2939", fg=self.ink, insertbackground=self.ink,
                         wrap="word", relief="flat", padx=10, pady=10)
        widget.pack(fill="both", expand=True, padx=8, pady=(4, 8))
        return widget

    def scrolling(self, parent):
        canvas = tk.Canvas(parent, bg=self.bg, highlightthickness=0)
        scrollbar = ttk.Scrollbar(parent, command=canvas.yview)
        scrollbar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        canvas.configure(yscrollcommand=scrollbar.set)
        body = tk.Frame(canvas, bg=self.bg)
        item = canvas.create_window(0, 0, window=body, anchor="nw")
        body.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(item, width=e.width))
        return body

    def field(self, parent, label, default=""):
        self.label(parent, label).pack(anchor="w", padx=10, pady=(8, 3))
        widget = ttk.Entry(parent)
        widget.insert(0, default)
        widget.pack(fill="x", padx=10)
        return widget

    def choice(self, parent, label, values):
        self.label(parent, label).pack(anchor="w", padx=10, pady=(8, 3))
        widget = ttk.Combobox(parent, values=values, state="readonly")
        if values:
            widget.set(values[0])
        widget.pack(fill="x", padx=10)
        return widget

    def text(self, parent, label, height):
        self.label(parent, label).pack(anchor="w", padx=10, pady=(8, 3))
        return self.textbox(parent, height)

    def mode(self):
        kind = KINDS.get(self.kind.get(), self.kind.get())
        for group in (self.target_group, self.watch_group, self.schedule_group):
            group.pack_forget()
        # Pack before the notification checkbox so form order stays predictable.
        anchor = next(w for w in self.notify_widget_parent() if isinstance(w, tk.Checkbutton))
        if kind in ("document", "file_check", "file_review"):
            self.target_group.pack(fill="x", before=anchor)
        if kind == "screen_monitor":
            self.watch_group.pack(fill="x", before=anchor)
        else:
            self.schedule_group.pack(fill="x", before=anchor)

    def notify_widget_parent(self):
        return self.target_group.master.winfo_children()

    def refresh(self):
        tasks, owners, notices = self.store.tasks(), self.store.owners(), self.store.notices()
        signature = json.dumps(([t.model_dump() for t in tasks], [p.model_dump() for p in owners], notices,
                               [(r["id"], r["status"]) for r in self.store.history()]), sort_keys=True)
        if signature == getattr(self, "signature", None):
            return
        self.signature = signature
        selected = self.table.selection()
        self.table.delete(*self.table.get_children())
        names = {o.id: o.name for o in owners}
        self.owner_map = {o.name: o.id for o in owners}
        self.target_map = {f"{names.get(t.agents[0], 'Agent')} · {t.title}": t.id for t in tasks}
        self.player.talk_to.configure(values=["General request", *self.target_map])
        self.owner.configure(values=list(self.owner_map))
        if self.owner.get() not in self.owner_map and owners:
            self.owner.set(owners[0].name)
        self.agent_list.delete(0, "end")
        for owner in owners:
            self.agent_list.insert("end", owner.name)
        for task in tasks:
            runs = self.store.history(task.id)
            status = runs[0]["status"].replace("_", " ") if runs else "ready"
            if not task.enabled:
                status = "paused" if task.schedule != "manual" else status
            next_run = datetime.fromisoformat(task.next_run).astimezone(ZoneInfo(task.timezone)).strftime("%d %b %H:%M") if task.next_run else "—"
            self.table.insert("", "end", iid=task.id, text=task.title,
                              values=(names.get(task.agents[0], "Choose owner"), status.title(), next_run))
        if selected and self.table.exists(selected[0]):
            self.table.selection_set(selected[0])
        self.feedback.configure(state="normal")
        self.feedback.delete("1.0", "end")
        self.feedback.insert("1.0", "\n\n".join(f"{n['title']}\n{n['message']}\n{n['created'][:19]} · {n['delivery']}" for n in notices[:30]) or "Your agents' feedback and saved notes will appear here.")
        self.feedback.configure(state="disabled")
        if not tasks:
            self.render("No jobs yet. Create an agent owner, then give it a scheduled action or a screen watch.")

    def render(self, text):
        self.results.configure(state="normal")
        self.results.delete("1.0", "end")
        self.results.insert("1.0", text)
        self.results.configure(state="disabled")

    def selected_task(self):
        selected = self.table.selection()
        if not selected:
            raise ValueError("Select a job first")
        return self.store.get_task(selected[0])

    def show_history(self, _=None):
        try:
            task = self.selected_task()
            self.player.talk_to.set(next((label for label, task_id in self.target_map.items() if task_id == task.id), "General request"))
            runs = self.store.history(task.id)
            latest = runs[0] if runs else None
            result = latest["result"] if latest and latest["result"] else {}
            lines = [task.title, f"Agent: {self.table.item(task.id)['values'][0]}",
                     f"Status: {latest['status'].replace('_', ' ') if latest else 'not run'}",
                     result.get("support_request") or result.get("message", "")]
            for review in result.get("reviews", []):
                lines += [review["summary"], *review["findings"]]
            if "python_syntax" in result:
                lines.append("Python syntax: " + result["python_syntax"])
            lines += ["", "Recent runs:"] + [f"{r['started'][:19]} — {r['status'].replace('_', ' ')}" for r in runs[:5]]
            self.render("\n".join(lines))
        except ValueError:
            pass

    def new_task(self):
        self.task_id, self.binding = None, {}
        for widget in (self.title, self.project, self.file, self.window_title, self.threshold):
            widget.delete(0, "end")
        self.instruction.delete("1.0", "end")
        self.region_label.set("No region selected")
        self.tabs.select(1)

    def use_request(self):
        text = self.player.task.get("1.0", "end").strip()
        if text:
            self.instruction.delete("1.0", "end")
            self.instruction.insert("1.0", text)

    def edit_task(self):
        try:
            task = self.selected_task()
            self.task_id = task.id
            for widget, text in [(self.title, task.title), (self.project, task.project), (self.file, task.file),
                                 (self.time, task.time), (self.timezone, task.timezone), (self.window_title, task.window_title),
                                 (self.interval, str(task.interval_seconds)), (self.threshold, "" if task.threshold is None else str(task.threshold))]:
                widget.delete(0, "end")
                widget.insert(0, text)
            self.kind.set(next(k for k, v in KINDS.items() if v == task.kind))
            self.condition.set(next(k for k, v in MODES.items() if v == task.condition_mode))
            self.owner.set(next((p.name for p in self.store.owners() if p.id == task.agents[0]), ""))
            self.app.set(task.app)
            self.schedule.set(task.schedule if task.schedule != "interval" else "manual")
            self.notify.set(task.notify)
            self.binding = dict(region=task.region, window_process=task.window_process)
            self.region_label.set(f"Region: {task.region}" if task.region else "No region selected")
            self.instruction.delete("1.0", "end")
            self.instruction.insert("1.0", task.instruction)
            self.mode()
            self.tabs.select(1)
        except ValueError as exc:
            self.message.set(str(exc))

    def save_task(self):
        try:
            kind = KINDS.get(self.kind.get(), self.kind.get())
            data = dict(title=self.title.get(), kind=kind, app=self.app.get(), project=self.project.get(), file=self.file.get(),
                instruction=self.instruction.get("1.0", "end").strip(), agents=[self.owner_map[self.owner.get()]],
                schedule="interval" if kind == "screen_monitor" else self.schedule.get(), time=self.time.get(),
                timezone=self.timezone.get(), notify=self.notify.get(), enabled=False, interval_seconds=int(self.interval.get()),
                condition_mode=MODES[self.condition.get()], threshold=float(self.threshold.get()) if self.threshold.get().strip() else None,
                window_title=self.window_title.get(), **self.binding)
            if self.task_id:
                data["id"] = self.task_id
            saved = self.store.save_task(TaskDefinition(**data))
            self.task_id = saved.id
            self.refresh()
            self.table.selection_set(saved.id)
            self.tabs.select(0)
            self.message.set("Job saved and paused. Press Start when you are ready.")
        except (ValueError, KeyError) as exc:
            self.message.set(str(exc).splitlines()[0])

    def new_agent(self):
        self.agent_id = None
        self.agent_name.delete(0, "end")
        self.agent_instructions.delete("1.0", "end")

    def edit_agent(self, _=None):
        selected = self.agent_list.curselection()
        if selected:
            agent = self.store.owners()[selected[0]]
            self.agent_id = agent.id
            self.agent_name.delete(0, "end")
            self.agent_name.insert(0, agent.name)
            self.agent_instructions.delete("1.0", "end")
            self.agent_instructions.insert("1.0", agent.instructions)

    def save_agent(self):
        try:
            data = dict(name=self.agent_name.get(), instructions=self.agent_instructions.get("1.0", "end").strip())
            if self.agent_id:
                data["id"] = self.agent_id
            self.agent_id = self.store.save_profile(AgentProfile(**data)).id
            self.refresh()
            self.message.set("Agent saved. Assign this owner to a job.")
        except ValueError as exc:
            self.message.set(str(exc).splitlines()[0])

    def toggle(self):
        try:
            task = self.selected_task()
            if task.schedule == "manual":
                self.start(task)
                return
            if task.enabled:
                self.store.pause_task(task.id)
                self.store.request_cancel(task.id)
            else:
                task.enabled = True
                self.store.save_task(task)
            self.refresh()
            self.next_poll = 0
        except ValueError as exc:
            self.message.set(str(exc))

    def run_selected(self):
        try:
            self.start(self.selected_task())
        except ValueError as exc:
            self.message.set(str(exc))

    def start(self, task, scheduled=False):
        if self.running or self.player.phase != "ready":
            self.message.set("Waiting for the current request to finish.")
            return
        self.player.begin()
        self.player.busy("running", task.title + "…")
        launcher = Launcher(dict(self.player.config))
        launcher.base = self.player.path.resolve().parent
        self.running = TaskRunner(self.store, launcher, self.player.config, model_factory=self.player.model_factory,
                                  on_event=self.player.events.put)
        self.running_id = task.id
        generation = self.player.generation
        runner = self.running
        def work():
            try:
                result = runner.run(task.id, scheduled)
                self.player.events.put({"role": "finished", "message": result.get("support_request") or result.get("message") or result["status"].replace("_", " "), "generation": generation})
            except Exception as exc:
                self.player.events.put({"role": "finished", "message": f"Agent needs support ({type(exc).__name__})", "generation": generation})
            finally:
                self.player.events.put({"role": "task_finished", "message": task.id})
        threading.Thread(target=work, daemon=True).start()

    def background(self, enabled):
        try:
            if not self.player.path.is_file():
                raise ValueError("Save Settings first")
            from .background import register
            status = register(self.player.path, self.store.path, enabled)
            self.message.set(status)
            self.player.settings_status.set(status)
        except Exception as exc:
            status = str(exc) if isinstance(exc, (ValueError, RuntimeError)) else type(exc).__name__
            self.message.set(status)
            self.player.settings_status.set(status)

    def cancel(self):
        if self.running:
            self.store.pause_task(self.running_id)
            self.running.cancel()
            self.player.pending.set()
            self.player.busy("cancelling", "Cancelling request…")
        else:
            try:
                self.store.pause_task(self.selected_task().id)
                self.message.set("Cancellation requested" if self.store.request_cancel(self.selected_task().id) else "This job is not running")
            except ValueError as exc:
                self.message.set(str(exc))

    def pick_region(self):
        from .region_picker import select_region
        def selected(box):
            try:
                from .screen_watch import WindowRegion
                self.binding = WindowRegion().bind(box, self.app.get())
                self.window_title.delete(0, "end")
                self.window_title.insert(0, self.binding.pop("window_title"))
                self.region_label.set(f"Selected {box[2]} × {box[3]} pixels")
                self.message.set("Region selected. Save and explicitly Start the watch to send images to your provider.")
            except Exception as exc:
                self.message.set(str(exc))
        select_region(self.player.root, selected)

    def tick(self):
        now = time.monotonic()
        if now >= self.refresh_at:
            self.refresh_at = now + 3
            self.refresh()
        if now >= self.next_poll:
            self.next_poll = now + 5
            from .background import interactive_available
            if not self.running and self.player.phase == "ready" and interactive_available():
                due = self.store.due()
                if due:
                    self.start(due[0], scheduled=True)
