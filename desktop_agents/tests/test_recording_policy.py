from io import BytesIO
from threading import Event
from unittest.mock import patch
import types
import wave
import unittest
from desktop_agents import Launcher, DesktopAgent, Cancelled
from desktop_agents.voice import record_wav


class RecordingPolicyTests(unittest.TestCase):
    def test_early_finish_returns_audio_without_waiting_for_cap(self):
        finish, cancel = Event(), Event()
        reads = []
        class Stream:
            def __enter__(self): return self
            def __exit__(self, *_): pass
            def read(self, count):
                reads.append(count)
                if len(reads) == 2:
                    finish.set()
                return b"\x01\x00" * count, False
        with patch.dict("sys.modules", {"sounddevice": types.SimpleNamespace(RawInputStream=lambda **_: Stream())}):
            audio = record_wav(cancel, finish=finish)
        with wave.open(BytesIO(audio)) as wav:
            self.assertEqual(wav.getnframes(), 3200)
        self.assertEqual(len(reads), 2)

    def test_cancel_wins_over_finish(self):
        cancel, finish = Event(), Event()
        cancel.set()
        finish.set()
        class Stream:
            def __enter__(self): return self
            def __exit__(self, *_): pass
            def read(self, _): raise AssertionError("Cancelled recording must not read")
        with patch.dict("sys.modules", {"sounddevice": types.SimpleNamespace(RawInputStream=lambda **_: Stream())}):
            with self.assertRaises(Cancelled):
                record_wav(cancel, finish=finish)

    def test_domain_policy_rejects_lookalike_suffix(self):
        launcher = Launcher({"allowed_domains": ["google.com"],
                             "sites": {"Bad": "https://evilgoogle.com/"}})
        with self.assertRaises(ValueError):
            launcher.command({"app": "firefox", "target": "Bad"})

    def test_disabled_visual_app_never_launches(self):
        class Model:
            def ask(self, role, prompt, schema, frame=None):
                return schema(app="notepad", goal="Open Notepad", steps=["Open it"])
        class Desktop:
            def open(self, _): raise AssertionError("Disabled app must not launch")
        with self.assertRaises(ValueError):
            DesktopAgent(Model(), Desktop(), launcher=Launcher({"allowed_apps": []})).run("Open Notepad")
