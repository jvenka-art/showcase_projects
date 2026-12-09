"""Task persistence, assignment, scheduling and runner checks without real apps/APIs."""

from datetime import datetime, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest
from desktop_agents.tasks import AgentProfile, TaskDefinition, TaskStore, next_daily
from desktop_agents.task_runner import TaskRunner
from desktop_agents.launching import Launcher
from desktop_agents.background import scheduler_command, scheduler_name, scheduler_xml, sweep


class TaskTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.now = datetime(2026, 12, 9, 3, 0, tzinfo=timezone.utc)
        self.store = TaskStore(self.root / "tasks.db", clock=lambda: self.now)
        self.owner = self.store.save_profile(AgentProfile(name="Code reviewer", role="reviewer"))
        self.file = self.root / "example.py"
        self.file.write_text("value = 1\n")
        self.launcher = Launcher({"project_roots": [str(self.root)]}, spawn=lambda *args, **kwargs: None)
        self.launcher._executable = lambda _: "Code.exe"

    def task(self, **kwargs):
        data = dict(title="Verify file", kind="file_check", app="vscode", project=str(self.root),
                    file="example.py", instruction="Check this file", agents=[self.owner.id])
        data.update(kwargs)
        return self.store.save_task(TaskDefinition(**data))

    def runner(self, factory=lambda *_: None):
        return TaskRunner(self.store, self.launcher, {}, model_factory=factory)

    def test_persistence_and_snapshot_survives_agent_edits(self):
        task = self.task()
        run_id, snapshot = self.store.claim(task.id)
        self.owner.name = "Renamed reviewer"
        self.store.save_profile(self.owner)
        reopened = TaskStore(self.store.path)
        self.assertEqual(reopened.history(task.id)[0]["snapshot"]["agents"][0]["name"], "Code reviewer")
        self.assertEqual(reopened.tasks()[0].title, "Verify file")

    def test_daily_time_is_converted_to_utc_and_claimed_once(self):
        task = self.task(schedule="daily", time="09:00", enabled=True)
        self.assertEqual(task.next_run, "2026-12-09T03:30:00+00:00")
        self.assertEqual(self.store.due(), [])
        self.now = datetime(2026, 12, 9, 4, 0, tzinfo=timezone.utc)
        self.assertEqual(len(self.store.due()), 1)
        self.assertIsNotNone(self.store.claim(task.id, scheduled=True))
        self.assertIsNone(self.store.claim(task.id, scheduled=True))
        self.assertEqual(self.store.get_task(task.id).next_run, "2026-12-10T03:30:00+00:00")

    def test_only_one_task_can_hold_runner(self):
        first, second = self.task(), self.task(title="Second")
        run_id, _ = self.store.claim(first.id)
        self.assertIsNone(self.store.claim(second.id))
        self.store.finish(run_id, "cancelled", {})
        self.assertIsNotNone(self.store.claim(second.id))

    def test_task_cannot_be_edited_while_running(self):
        task = self.task()
        self.store.claim(task.id)
        with self.assertRaises(ValueError):
            self.store.save_task(task)

    def test_agent_role_cannot_change_when_assigned(self):
        self.task()
        self.owner.role = "planner"
        with self.assertRaises(ValueError):
            self.store.save_profile(self.owner)

    def test_invalid_assignment_and_time_rejected(self):
        with self.assertRaises(ValueError):
            self.task(agents=["missing"])
        with self.assertRaises(ValueError):
            self.task(time="29:00")
        with self.assertRaises(ValueError):
            self.task(kind="app")

    def test_file_checks_establish_baseline_and_detect_change(self):
        task = self.task()
        first = self.runner().run(task.id)
        self.assertEqual(first["status"], "complete")
        self.assertIsNone(first["changed"])
        self.assertEqual(first["python_syntax"], "valid")
        self.assertFalse(self.runner().run(task.id)["changed"])
        self.file.write_text("value = 2\n")
        self.assertTrue(self.runner().run(task.id)["changed"])

    def test_syntax_issue_requests_support_and_pauses_schedule(self):
        task = self.task(schedule="daily", enabled=True)
        self.file.write_text("def broken(\n")
        result = self.runner().run(task.id)
        self.assertEqual(result["status"], "needs_support")
        self.assertIn("python_syntax", result)
        self.assertFalse(self.store.get_task(task.id).enabled)
        self.assertIsNone(self.store.get_task(task.id).next_run)

    def test_file_escape_never_launches_or_reads(self):
        task = self.task(file="../outside.py")
        result = self.runner().run(task.id)
        self.assertEqual(result["status"], "needs_support")

    def test_named_reviewers_are_called_and_reported(self):
        task = self.task(kind="file_review")
        prompts = []
        class Model:
            def ask(self, role, prompt, schema, frame=None):
                prompts.append(prompt)
                return schema(summary="Reviewed", findings=["Add a descriptive variable name"])
        result = self.runner(lambda *_: Model()).run(task.id)
        self.assertEqual(result["status"], "reviewed")
        self.assertEqual(result["reviews"][0]["agent"], "Code reviewer")
        self.assertIn("Code reviewer", prompts[0])

    def test_file_mutation_during_review_is_not_accepted(self):
        task = self.task(kind="file_review")
        source = self.file
        class Model:
            def ask(self, role, prompt, schema, frame=None):
                source.write_text("value = 99\n")
                return schema(summary="Old version", findings=[])
        self.assertEqual(self.runner(lambda *_: Model()).run(task.id)["status"], "needs_support")

    def test_cancel_during_review_does_not_publish_success(self):
        task = self.task(kind="file_review")
        class Model:
            def ask(self, role, prompt, schema, frame=None):
                runner.cancel()
                return schema(summary="Ignored", findings=[])
        runner = self.runner(lambda *_: Model())
        self.assertEqual(runner.run(task.id)["status"], "cancelled")
        self.assertEqual(self.store.history(task.id)[0]["status"], "cancelled")

    def test_remote_cancel_is_seen_by_running_agent(self):
        task = self.task(kind="file_review")
        store = TaskStore(self.store.path)
        class Model:
            def ask(self, role, prompt, schema, frame=None):
                store.request_cancel(task.id)
                return schema(summary="Ignored after cancellation", findings=[])
        result = self.runner(lambda *_: Model()).run(task.id)
        self.assertEqual(result["status"], "cancelled")

    def test_reviewer_can_ask_a_specific_support_question(self):
        task = self.task(kind="file_review", schedule="daily", enabled=True)
        class Model:
            def ask(self, role, prompt, schema, frame=None):
                return schema(summary="Missing acceptance criterion", findings=[],
                              support_request="Should negative values be allowed?")
        result = self.runner(lambda *_: Model()).run(task.id)
        self.assertEqual(result["status"], "needs_support")
        self.assertIn("negative values", result["support_request"])
        self.assertFalse(self.store.get_task(task.id).enabled)

    def test_crashed_owner_recovered_but_live_owner_retained(self):
        task = self.task()
        run_id, snapshot = self.store.claim(task.id)
        self.store.recover_interrupted()
        self.assertEqual(self.store.history()[0]["status"], "running")
        snapshot["owner"]["created"] = -1
        with self.store.connect() as db:
            db.execute("UPDATE runs SET snapshot=? WHERE id=?", (json.dumps(snapshot), run_id))
        self.store.recover_interrupted()
        self.assertEqual(self.store.history()[0]["status"], "interrupted")

    def test_background_registration_arguments_are_scoped(self):
        args = scheduler_command(self.root / "config with spaces.json", self.store.path, xml_path="test.xml")
        xml = scheduler_xml(self.root / "config with spaces.json", self.store.path, "example\\user")
        self.assertIn("InteractiveToken", xml)
        self.assertIn("LeastPrivilege", xml)
        self.assertIn("IgnoreNew", xml)
        self.assertIn("desktop_agents.background", xml)
        self.assertIn("/XML", args)
        self.assertEqual(args[args.index("/TN")+1], scheduler_name(self.root / "config with spaces.json"))

    def test_background_waits_for_unlocked_desktop_and_open_player(self):
        with patch("desktop_agents.background.interactive_available", return_value=False):
            sweep("nonexistent-config", "nonexistent-db")

    def test_background_recognizes_full_panel_command(self):
        from types import SimpleNamespace
        from desktop_agents.background import overlay_running
        process = SimpleNamespace(info={"cmdline": ["pythonw.exe", "-m", "desktop_agents.overlay", "--panel"]})
        with patch("psutil.process_iter", return_value=[process]):
            self.assertTrue(overlay_running())
        with patch("desktop_agents.background.interactive_available", return_value=True), patch(
                "desktop_agents.background.overlay_running", return_value=True):
            sweep("nonexistent-config", "nonexistent-db")


if __name__ == "__main__":
    unittest.main()
