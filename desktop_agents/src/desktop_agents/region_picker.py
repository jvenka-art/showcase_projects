"""User-drawn region selection; choosing a region does not capture or upload it."""
import tkinter as tk


def select_region(root, callback):
    root.withdraw()
    overlay = tk.Toplevel(root)
    overlay.overrideredirect(True)
    overlay.attributes("-topmost", True)
    overlay.attributes("-alpha", .35)
    overlay.geometry(f"{root.winfo_screenwidth()}x{root.winfo_screenheight()}+0+0")
    canvas = tk.Canvas(overlay, bg="#101823", cursor="crosshair", highlightthickness=0)
    canvas.pack(fill="both", expand=True)
    canvas.create_text(30, 30, text="Drag inside the target app. Escape cancels.", fill="white", anchor="nw", font=("Segoe UI", 16))
    state = {}
    def press(event):
        state.update(x=event.x_root, y=event.y_root)
        state["rect"] = canvas.create_rectangle(event.x, event.y, event.x, event.y, outline="#75e2c2", width=3)
    def drag(event):
        if "rect" in state:
            canvas.coords(state["rect"], state["x"], state["y"], event.x, event.y)
    def release(event):
        if "x" not in state:
            return
        box = (min(state["x"], event.x_root), min(state["y"], event.y_root),
               abs(state["x"]-event.x_root), abs(state["y"]-event.y_root))
        overlay.destroy()
        # Inspect the window underneath before restoring the main panel over it.
        def finish():
            try:
                callback(box)
            finally:
                root.deiconify()
                root.lift()
        root.after(100, finish)
    canvas.bind("<ButtonPress-1>", press)
    canvas.bind("<B1-Motion>", drag)
    canvas.bind("<ButtonRelease-1>", release)
    overlay.bind("<Escape>", lambda _: (overlay.destroy(), root.deiconify()))
    overlay.focus_force()
