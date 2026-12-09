"""Floating play control plus Windows tray icon. All Tk actions stay on its thread."""
import tkinter as tk


class CompactShell:
    def __init__(self, player, compact=True):
        self.player, self.root, self.compact_mode = player, player.root, compact
        self.icon = None
        self.root.protocol("WM_DELETE_WINDOW", self.hide_panel)
        self.root.bind("<Unmap>", self.on_minimize)
        self.bubble = tk.Toplevel(self.root)
        self.bubble.title("Desktop Agents Play")
        self.bubble.overrideredirect(True)
        self.bubble.attributes("-topmost", True)
        self.bubble.configure(bg="#ff00ff")
        self.bubble.attributes("-transparentcolor", "#ff00ff")
        self.bubble.geometry("72x72+40+150")
        self.canvas = tk.Canvas(self.bubble, width=72, height=72, bg="#ff00ff", highlightthickness=0, cursor="hand2")
        self.canvas.pack()
        self.menu = tk.Menu(self.bubble, tearoff=False)
        for label, fn in [("Open panel", self.show_panel), ("Record / stop recording", self.record),
                          ("Pause all agents", self.pause_all), ("Mute / unmute feedback", self.mute), ("Exit", self.quit)]:
            self.menu.add_command(label=label, command=fn)
        self.canvas.bind("<ButtonPress-1>", self.press)
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<ButtonRelease-1>", self.release)
        self.canvas.bind("<Button-3>", lambda e: self.menu.tk_popup(e.x_root, e.y_root))
        self.player.shell = self
        self.draw()
        if compact:
            self.root.withdraw()
        else:
            self.bubble.withdraw()
        self.start_tray()

    def draw(self):
        recording = self.player.phase == "recording"
        color = "#f29b8e" if recording else "#75e2c2"
        self.canvas.delete("all")
        self.canvas.create_oval(4, 4, 68, 68, fill="#101823", outline=color, width=3)
        if recording:
            self.canvas.create_rectangle(25, 25, 47, 47, fill=color, outline="")
        else:
            self.canvas.create_polygon(28, 22, 28, 50, 50, 36, fill=color, outline="")
        if self.player.phase not in ("ready", "recording"):
            self.canvas.create_oval(53, 7, 65, 19, fill="#f3c77c", outline="")

    def press(self, event):
        self.origin = (event.x_root, event.y_root, self.bubble.winfo_x(), self.bubble.winfo_y())
        self.moved = False

    def drag(self, event):
        x, y, left, top = self.origin
        dx, dy = event.x_root-x, event.y_root-y
        self.moved = self.moved or abs(dx)+abs(dy) > 5
        self.bubble.geometry(f"+{max(0,left+dx)}+{max(0,top+dy)}")

    def release(self, event):
        if not self.moved:
            self.record()

    def record(self):
        self.player.record_or_finish()

    def show_panel(self):
        self.compact_mode = False
        self.bubble.withdraw()
        self.root.deiconify()
        self.root.lift()

    def hide_panel(self):
        self.compact_mode = True
        self.root.withdraw()
        self.bubble.deiconify()
        self.bubble.lift()

    def on_minimize(self, _):
        if self.root.state() == "iconic":
            self.root.after(10, self.hide_panel)

    def pause_all(self):
        for task in self.player.tasks_pane.store.tasks():
            self.player.tasks_pane.store.pause_task(task.id)
            self.player.tasks_pane.store.request_cancel(task.id)
        self.player.cancel()
        self.player.tasks_pane.refresh()

    def mute(self):
        enabled = not self.player.config.get("spoken_feedback", True)
        self.player.config["spoken_feedback"] = enabled
        self.player.spoken_feedback.set(enabled)
        self.player.path.write_text(__import__('json').dumps(self.player.config, indent=2), encoding="utf-8")
        if not enabled:
            self.player.tasks_pane.store.mute_pending()

    def start_tray(self):
        try:
            import pystray
            from PIL import Image, ImageDraw
            icon = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
            draw = ImageDraw.Draw(icon)
            draw.ellipse((2, 2, 62, 62), fill="#101823", outline="#75e2c2", width=3)
            draw.polygon([(25, 18), (25, 46), (46, 32)], fill="#75e2c2")
            def post(action):
                return lambda *_: self.player.events.put({"role": "shell", "message": action})
            menu = pystray.Menu(pystray.MenuItem("Open Desktop Agents", post("open"), default=True),
                pystray.MenuItem("Record / stop recording", post("record")),
                pystray.MenuItem("Pause all agents", post("pause")),
                pystray.MenuItem("Mute / unmute feedback", post("mute")), pystray.MenuItem("Exit", post("quit")))
            self.icon = pystray.Icon("desktop-agents", icon, "Desktop Agents — ready to listen", menu)
            self.icon.run_detached()
        except Exception as exc:
            self.player.append({"role": "system", "message": f"Tray unavailable ({type(exc).__name__}); the floating control remains available."})

    def handle(self, action):
        {"open": self.show_panel, "record": self.record, "pause": self.pause_all,
         "mute": self.mute, "quit": self.quit}[action]()

    def quit(self):
        self.player.tasks_pane.store.pause_watches()
        if self.icon:
            self.icon.stop()
        if hasattr(self.player, "feedback_service"):
            self.player.feedback_service.stop.set()
        self.player.close()
