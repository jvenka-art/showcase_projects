"""No microphone, network, process launches or Windows input in these checks."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from desktop_agents import DesktopAgent, Launcher, Cancelled
from desktop_agents.voice import listen


class LaunchVoiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.project_root = self.root / "ChatGPT"
        self.project = self.project_root / "Project One" / "nested"
        self.project.mkdir(parents=True)
        self.firefox, self.code = self.root / "firefox.exe", self.root / "Code.exe"
        self.firefox.touch()
        self.code.touch()
        self.calls = []
        self.launcher = Launcher({"sites": {"Gmail": "https://mail.google.com/"},
            "project_roots": [str(self.project_root)],
            "executables": {"firefox": str(self.firefox), "vscode": str(self.code)}},
            spawn=lambda args, **kwargs: self.calls.append((args, kwargs)))

    def test_firefox_fixed_arguments(self):
        self.launcher.open("firefox", "gmail")
        args, options = self.calls[0]
        self.assertEqual(args[1:], ["-new-tab", "https://mail.google.com/"])
        self.assertFalse(options["shell"])

    def test_nested_and_absolute_folders(self):
        for target in ("Project One/nested", str(self.project)):
            args = self.launcher.command({"app": "vscode", "target": target})
            self.assertEqual(args[1:], ["--new-window", str(self.project.resolve())])

    def test_folder_escape_and_missing_rejected(self):
        for target in ("..", "../../", str(self.root), "Missing", "Project One/../../"):
            with self.subTest(target=target), self.assertRaises(ValueError):
                self.launcher.command({"app": "vscode", "target": target})
        self.assertEqual(self.calls, [])

    def test_unconfigured_site_rejected(self):
        with self.assertRaises(ValueError):
            self.launcher.open("firefox", "https://other.example/")

    def test_unsafe_urls_rejected(self):
        for url in ("file:///C:/secret", "javascript:alert(1)", "http://example.com", "https://user:pass@example.com/", "https://example.com/a b"):
            self.launcher.config["sites"]["Bad"] = url
            with self.subTest(url=url), self.assertRaises(ValueError):
                self.launcher.open("firefox", "Bad")

    def test_launch_graph_skips_screen_tools(self):
        class Model:
            def ask(self, role, prompt, schema, frame=None):
                if role != "planner" or frame is not None:
                    raise AssertionError("Only text planning is needed")
                return schema(app="firefox", target="Gmail", goal="Open Gmail", steps=["Open Gmail"])
        class ForbiddenDesktop:
            def __getattr__(self, name):
                raise AssertionError("Visual desktop must not be touched")
        result = DesktopAgent(Model(), ForbiddenDesktop(), launcher=self.launcher).run("Open Gmail")
        self.assertEqual(result["status"], "launch_requested")
        self.assertEqual(result["receipt"]["target"], "Gmail")
        self.assertNotIn("verdict", result)

    def test_voice_does_not_execute_a_task(self):
        text = listen(None, Event(), recorder=lambda _: b"audio",
                      transcriber=lambda *_: "Open Gmail in Firefox")
        self.assertEqual(text, "Open Gmail in Firefox")
        self.assertEqual(self.calls, [])

    def test_cancel_before_recording(self):
        stop = Event()
        stop.set()
        with self.assertRaises(Cancelled):
            listen(None, stop, recorder=lambda _: self.fail("Must not record"))

    def test_cancel_prevents_audio_upload(self):
        stop = Event()
        def record(_):
            stop.set()
            return b"audio"
        with self.assertRaises(Cancelled):
            listen(None, stop, recorder=record, transcriber=lambda *_: self.fail("Must not upload"))

    def test_cancel_discards_transcript(self):
        stop = Event()
        def transcribe(*_):
            stop.set()
            return "Open Gmail"
        with self.assertRaises(Cancelled):
            listen(None, stop, recorder=lambda _: b"audio", transcriber=transcribe)


if __name__ == "__main__":
    unittest.main()
