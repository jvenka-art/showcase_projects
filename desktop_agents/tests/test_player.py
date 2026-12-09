"""Player lifecycle tests use fake voice services; never record or call a model."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import time
import tkinter as tk
import unittest
from desktop_agents.models import Cancelled
from desktop_agents.overlay import Player
from desktop_agents.compact import CompactShell
from unittest.mock import patch


def fake_voice(model, cancel, finish=None, on_transcribing=None):
    while not finish.wait(.01):
        if cancel.is_set():
            raise Cancelled()
    if cancel.is_set():
        raise Cancelled()
    on_transcribing()
    return "Open Gmail in Firefox"


class PlayerTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.path = Path(self.temp.name) / "settings.json"
        self.path.write_text(json.dumps({"sites": {"Gmail": "https://mail.google.com/"}}))
        self.root = tk.Tk()
        self.player = Player(self.root, config_path=self.path,
                             model_factory=lambda *_: object(), voice_service=fake_voice)
        self.root.withdraw()

    def tearDown(self):
        self.player.close()
        self.temp.cleanup()

    def pump_until_ready(self):
        end = time.monotonic() + 3
        while self.player.phase != "ready" and time.monotonic() < end:
            self.root.update()
            time.sleep(.01)
        self.assertEqual(self.player.phase, "ready")

    def test_stop_recording_transcribes_without_cancelling(self):
        self.player.record_or_finish()
        self.assertEqual(self.player.record_button["text"], "Stop Recording")
        self.player.record_or_finish()
        self.assertFalse(self.player.pending.is_set())
        self.pump_until_ready()
        self.assertEqual(self.player.task.get("1.0", "end").strip(), "Open Gmail in Firefox")
        self.assertEqual(self.player.record_button["text"], "Record")

    def test_cancel_discards_queued_transcript(self):
        self.player.record_or_finish()
        self.player.record_or_finish()
        self.player.cancel()
        self.pump_until_ready()
        self.assertEqual(self.player.task.get("1.0", "end").strip(), "")
        self.assertEqual(self.player.status.get(), "Request cancelled")

    def test_settings_saved_as_runtime_policy(self):
        self.player.apps["firefox"].set(False)
        self.player.domains.delete(0, "end")
        self.player.domains.insert(0, "google.com")
        self.player.save_settings()
        saved = json.loads(self.path.read_text())
        self.assertNotIn("firefox", saved["allowed_apps"])
        self.assertEqual(saved["allowed_domains"], ["google.com"])

    def test_settings_cannot_change_during_recording(self):
        before = self.path.read_text()
        self.player.record_or_finish()
        self.player.save_settings()
        self.assertEqual(self.path.read_text(), before)
        self.player.cancel()
        self.pump_until_ready()

    def test_floating_control_can_show_and_hide_panel_without_recording(self):
        with patch.object(CompactShell, "start_tray"):
            shell = CompactShell(self.player)
        self.assertTrue(shell.compact_mode)
        self.assertEqual(self.root.state(), "withdrawn")
        shell.show_panel()
        self.assertFalse(shell.compact_mode)
        self.assertEqual(shell.bubble.state(), "withdrawn")
        shell.hide_panel()
        self.assertTrue(shell.compact_mode)
        self.assertEqual(self.player.phase, "ready")

    def test_new_recording_cancels_active_work_and_ignores_stale_completion(self):
        self.player.begin()
        old_pending, old_generation = self.player.pending, self.player.generation
        self.player.busy("running", "Old work")
        self.player.record_or_finish()
        self.assertTrue(old_pending.is_set())
        self.player.events.put({"role": "finished", "message": "Old result", "generation": old_generation})
        self.root.after_cancel(self.player.timer)
        self.player.poll()
        self.assertEqual(self.player.phase, "recording")
        self.player.record_or_finish()
        self.pump_until_ready()
        self.assertNotIn("Old result", self.player.log.get("1.0", "end"))


if __name__ == "__main__":
    unittest.main()
