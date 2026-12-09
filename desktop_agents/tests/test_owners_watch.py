"""Synthetic model/frame tests. No real screen capture, microphone or API calls."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from unittest.mock import patch
from desktop_agents import AgentProfile, TaskDefinition, TaskStore, TaskRunner, Frame, Launcher, Cancelled
from desktop_agents.screen_watch import evaluate_watch, Reading, RegionUnavailable
from desktop_agents.owner_chat import talk_to_owner
from desktop_agents.feedback import Feedback, speak_text


class WatchOwnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = TaskStore(self.root / "tasks.db")
        self.owner = self.store.save_profile(AgentProfile(name="Price Watcher"))

    def watch(self, **kwargs):
        data = dict(title="Price", kind="screen_monitor", app="firefox", instruction="Observe the example price",
                    agents=[self.owner.id], schedule="interval", region=[0, 0, 100, 50],
                    window_process="firefox.exe", window_title="Example", condition_mode="below", threshold=100)
        data.update(kwargs)
        return self.store.save_task(TaskDefinition(**data))

    def evaluate(self, task, values):
        class Capture:
            def capture(self, task): return Frame(b"synthetic", 100, 50, "Example")
        class Model:
            def ask(self, role, prompt, schema, frame=None):
                item = values.pop(0)
                return item if isinstance(item, Reading) else schema(visible=True, matched=True, value=item)
        return evaluate_watch(task, Model(), Capture(), self.store)

    def test_below_threshold_is_confirmed_and_not_repeated_until_reset(self):
        task = self.watch()
        self.assertEqual(self.evaluate(task, [110])["status"], "watching")
        self.assertEqual(self.evaluate(task, [90, 89])["status"], "alert")
        self.assertEqual(self.evaluate(task, [88])["status"], "watching")
        self.assertEqual(self.evaluate(task, [105])["status"], "watching")
        self.assertEqual(self.evaluate(task, [80, 79])["status"], "alert")

    def test_false_fresh_observation_does_not_publish_alert(self):
        task = self.watch()
        self.assertEqual(self.evaluate(task, [90, 110])["status"], "waiting")
        self.assertEqual(self.store.notices(), [])

    def test_unreadable_numeric_value_does_not_reset_a_match(self):
        task = self.watch()
        self.evaluate(task, [90, 90])
        result = self.evaluate(task, [Reading(visible=True, matched=False, value=None)])
        self.assertEqual(result["status"], "waiting")
        self.assertTrue(self.store.watch_state(task.id)["matched"])

    def test_status_change_uses_a_baseline_and_fresh_confirmation(self):
        task = self.watch(condition_mode="changed", threshold=None)
        pending = Reading(visible=True, matched=False, text="Pending")
        ready = Reading(visible=True, matched=False, text="Ready")
        self.assertEqual(self.evaluate(task, [pending])["status"], "watching")
        self.assertEqual(self.evaluate(task, [ready, ready])["status"], "alert")
        self.assertEqual(self.evaluate(task, [ready])["status"], "watching")

    def test_hidden_region_waits_without_calling_model(self):
        class Capture:
            def capture(self, _): raise RegionUnavailable("Target covered")
        class Model:
            def ask(self, *_): raise AssertionError("No screenshot means no model call")
        self.assertEqual(evaluate_watch(self.watch(), Model(), Capture(), self.store)["status"], "waiting")

    def test_explicit_restart_and_criteria_change_reset_the_baseline(self):
        task = self.watch()
        self.store.watch_state(task.id, {"signature": "90", "matched": True})
        task.enabled = True
        task = self.store.save_task(task)
        self.assertEqual(self.store.watch_state(task.id), {})
        self.store.watch_state(task.id, {"signature": "90", "matched": True})
        task.threshold = 80
        self.store.save_task(task)
        self.assertEqual(self.store.watch_state(task.id), {})

    def test_enabled_watches_are_paused_on_explicit_start_reset(self):
        task = self.watch(enabled=True)
        self.assertTrue(self.store.get_task(task.id).enabled)
        self.store.pause_watches()
        self.assertFalse(self.store.get_task(task.id).enabled)
        self.assertIsNone(self.store.get_task(task.id).next_run)

    def test_owner_is_the_internal_team_for_a_visual_job(self):
        roles = []
        class Model:
            def ask(self, role, prompt, schema, frame=None):
                roles.append(role)
                self_outer.assertIn("Price Watcher", prompt)
                if role == "planner": return schema(app="notepad", goal="Type", steps=["Type"])
                if role == "observer": return schema(summary="Blank")
                if role == "action": return schema(kind="type", text="Hello", reason="Write greeting")
                return schema(done=True, summary="Hello visible")
        class Desktop:
            def open(self, _): pass
            def capture(self): return Frame(b"synthetic", 1, 1, "Notepad")
            def execute(self, _): pass
        self_outer = self
        task = self.store.save_task(TaskDefinition(title="Greeting", instruction="Type Hello", app="notepad", agents=[self.owner.id]))
        result = TaskRunner(self.store, Launcher(), {}, model_factory=lambda *_: Model(), desktop_factory=Desktop).run(task.id)
        self.assertEqual(result["status"], "complete")
        self.assertEqual(roles, ["planner", "observer", "action", "verifier"])

    def test_spoken_change_updates_only_the_selected_job(self):
        first, second = self.watch(), self.watch(title="Other")
        class Model:
            def ask(self, role, prompt, schema, frame=None):
                return schema(action="update_job", message="New threshold saved", threshold=75)
        reply = talk_to_owner(self.store, first.id, "Change threshold to 75", Model())
        self.assertEqual(self.store.get_task(first.id).threshold, 75)
        self.assertEqual(self.store.get_task(second.id).threshold, 100)
        self.assertIn("Updated", reply["message"])

    def test_cancelled_conversation_does_not_change_job(self):
        task = self.watch()
        class Model:
            def ask(self, role, prompt, schema, frame=None):
                return schema(action="update_job", message="Changed", threshold=1)
        with self.assertRaises(Cancelled):
            talk_to_owner(self.store, task.id, "Change", Model(), check=lambda: (_ for _ in ()).throw(Cancelled()))
        self.assertEqual(self.store.get_task(task.id).threshold, 100)

    def test_feedback_is_claimed_once_and_notes_are_not_spoken(self):
        self.store.notify(None, "Agent", "Status changed")
        self.store.notify(None, "Note", "Private local note", "note")
        spoken = []
        feedback = Feedback(self.store, speaker=spoken.append)
        self.assertTrue(feedback.deliver_one())
        self.assertFalse(feedback.deliver_one())
        self.assertEqual(spoken, ["Agent. Status changed"])

    def test_speech_failure_keeps_text_and_marks_delivery(self):
        self.store.notify(None, "Agent", "Needs your help")
        def fail(_): raise OSError("Voice unavailable")
        Feedback(self.store, speaker=fail).deliver_one()
        self.assertEqual(self.store.notices()[0]["delivery"], "speech_failed")
        self.assertEqual(self.store.notices()[0]["message"], "Needs your help")

    def test_speech_text_is_data_not_interpolated_script(self):
        captured = []
        text = 'Hello " ; this is text, not a command'
        speak_text(text, runner=lambda args, **kwargs: captured.append((args, kwargs)))
        args, options = captured[0]
        self.assertNotIn(text, args[-1])
        self.assertEqual(options["env"]["DESKTOP_AGENTS_SPEECH"], text)
        self.assertFalse(options["shell"])

    def test_office_opening_is_checked_before_success(self):
        file = self.root / "Report.docx"
        file.touch()
        launcher = Launcher({"project_roots": [str(self.root)]}, spawn=lambda *a, **k: None)
        launcher._executable = lambda _: "WINWORD.EXE"
        task = self.store.save_task(TaskDefinition(title="Morning report", kind="document", app="word",
            instruction="Open report", project=str(self.root), file=file.name, agents=[self.owner.id]))
        with patch("desktop_agents.screen_watch.wait_for_document", return_value={"window_title": "Report — Word"}):
            result = TaskRunner(self.store, launcher, {}).run(task.id)
        self.assertEqual(result["status"], "complete")
        self.assertIn("verification", result)

    def test_missing_document_verification_requests_support(self):
        file = self.root / "Report.docx"
        file.touch()
        launcher = Launcher({"project_roots": [str(self.root)]}, spawn=lambda *a, **k: None)
        launcher._executable = lambda _: "WINWORD.EXE"
        task = self.store.save_task(TaskDefinition(title="Report", kind="document", app="word", instruction="Open",
            project=str(self.root), file=file.name, agents=[self.owner.id]))
        with patch("desktop_agents.screen_watch.wait_for_document", side_effect=ValueError("Window not identified")):
            self.assertEqual(TaskRunner(self.store, launcher, {}).run(task.id)["status"], "needs_support")


if __name__ == "__main__":
    unittest.main()
