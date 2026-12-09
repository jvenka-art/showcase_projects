"""Real graph, fake model/desktop: no input, screenshots or paid requests."""

import unittest
from desktop_agents import DesktopAgent, Cancelled, Frame
from desktop_agents.models import Action, Plan


class FakeDesktop:
    def __init__(self):
        self.actions, self.opened = [], []
    def open(self, app):
        self.opened.append(app)
    def capture(self):
        return Frame(b"fake", 100, 100, "Disposable test window")
    def execute(self, action):
        self.actions.append(action)


class FakeModel:
    def __init__(self, done_after=1):
        self.roles, self.verified, self.done_after = [], 0, done_after
    def ask(self, role, prompt, schema, frame=None):
        self.roles.append(role)
        values = {"planner": {"app": "notepad", "goal": "Type hello", "steps": ["Type hello"]},
                  "observer": {"summary": "Empty editor"},
                  "action": {"kind": "type", "text": "hello", "reason": "Fill editor"}}
        if role == "verifier":
            self.verified += 1
            return schema(done=self.verified >= self.done_after, summary="Visible result")
        return schema(**values[role])


class AgentTests(unittest.TestCase):
    def test_real_graph_roles_and_completion(self):
        model, desktop, events = FakeModel(), FakeDesktop(), []
        result = DesktopAgent(model, desktop, on_event=events.append).run("Type hello")
        self.assertEqual(result["status"], "complete")
        self.assertEqual(model.roles, ["planner", "observer", "action", "verifier"])
        self.assertEqual(len(desktop.actions), 1)

    def test_conditional_retry(self):
        desktop = FakeDesktop()
        result = DesktopAgent(FakeModel(done_after=2), desktop).run("Type hello")
        self.assertEqual(result["count"], 2)
        self.assertEqual(result["status"], "complete")

    def test_bounded_failure(self):
        result = DesktopAgent(FakeModel(99), FakeDesktop(), max_steps=2).run("Type hello")
        self.assertEqual(result["status"], "step_limit")
        self.assertFalse(result["verdict"]["done"])

    def test_cancel_before_launch(self):
        desktop = FakeDesktop()
        agent = DesktopAgent(FakeModel(), desktop)
        agent.cancel()
        with self.assertRaises(Cancelled):
            agent.run("Type hello")
        self.assertEqual(desktop.opened, [])

    def test_cancel_during_model_prevents_action(self):
        class CancellingModel(FakeModel):
            def ask(self, role, prompt, schema, frame=None):
                if role == "action":
                    agent.cancel()
                return super().ask(role, prompt, schema, frame)
        desktop = FakeDesktop()
        agent = DesktopAgent(CancellingModel(), desktop)
        with self.assertRaises(Cancelled):
            agent.run("Type hello")
        self.assertEqual(desktop.actions, [])

    def test_invalid_actions_and_programs(self):
        for data in [{"kind": "shell", "reason": "No"}, {"kind": "click", "x": 2, "reason": "No"},
                     {"kind": "key", "key": "win", "reason": "No"},
                     {"kind": "type", "text": "line\ncommand", "reason": "No"}]:
            with self.assertRaises(ValueError):
                Action.model_validate(data)
        with self.assertRaises(ValueError):
            Plan(app="powershell", goal="No", steps=["No"])

    def test_desktop_error_is_not_success_and_lock_released(self):
        class Broken(FakeDesktop):
            def execute(self, action):
                raise RuntimeError("Focus lost")
        with self.assertRaises(RuntimeError):
            DesktopAgent(FakeModel(), Broken()).run("Type hello")
        self.assertEqual(DesktopAgent(FakeModel(), FakeDesktop()).run("Type hello")["status"], "complete")


if __name__ == "__main__":
    unittest.main()
