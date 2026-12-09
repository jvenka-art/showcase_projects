"""Actual Tk forms with temporary task data and fake launch/model tools."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import tkinter as tk
import unittest
from unittest.mock import patch
from desktop_agents.overlay import Player


class TasksPaneTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.root_path = Path(self.temp.name)
        self.path = self.root_path / "config.json"
        self.path.write_text(json.dumps({"project_roots": [str(self.root_path)]}))
        (self.root_path / "example.py").write_text("value = 1\n")
        self.root = tk.Tk()
        self.player = Player(self.root, config_path=self.path, model_factory=lambda *_: self.fail("No model needed"))
        self.root.withdraw()
        self.pane = self.player.tasks_pane

    def tearDown(self):
        self.player.close()
        self.temp.cleanup()

    def save_file_task(self):
        pane = self.pane
        pane.title.insert(0, "Verify fixture")
        pane.kind.set("file_check")
        pane.app.set("vscode")
        pane.project.insert(0, str(self.root_path))
        pane.file.insert(0, "example.py")
        pane.instruction.insert("1.0", "Check changes and Python syntax")
        pane.owner.set("My Assistant")
        pane.save_task()
        self.assertEqual(len(pane.store.tasks()), 1)

    def test_create_assign_list_and_edit_task(self):
        self.save_file_task()
        task = self.pane.store.tasks()[0]
        self.assertEqual(self.pane.table.item(task.id)["values"][0], "My Assistant")
        self.assertEqual(len(self.pane.store.owners()), 1)
        self.assertFalse(hasattr(self.pane, "agent_role"))
        self.pane.edit_task()
        self.assertEqual(self.pane.file.get(), "example.py")

    def test_run_now_retains_result_and_updates_status(self):
        self.save_file_task()
        with patch("desktop_agents.launching.Launcher.open_file", return_value={"status": "launch_requested"}):
            self.pane.run_selected()
            deadline = time.monotonic() + 4
            while self.pane.running and time.monotonic() < deadline:
                self.root.update()
                time.sleep(.01)
        self.assertIsNone(self.pane.running)
        self.assertEqual(self.pane.store.history()[0]["status"], "complete")
        self.assertIn("Python syntax", self.pane.results.get("1.0", "end"))

    def test_create_named_agent_and_copy_voice_request(self):
        pane = self.pane
        pane.agent_name.insert(0, "Python specialist")
        pane.agent_instructions.insert("1.0", "Look for edge cases")
        pane.save_agent()
        self.assertEqual(pane.store.profiles()[-1].name, "Python specialist")
        self.player.task.insert("1.0", "Verify the file every day")
        pane.use_request()
        self.assertEqual(pane.instruction.get("1.0", "end").strip(), "Verify the file every day")


if __name__ == "__main__":
    unittest.main()
