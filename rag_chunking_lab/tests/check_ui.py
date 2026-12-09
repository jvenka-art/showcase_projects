"""Streamlit interaction checks: run directly after installing the project."""

from pathlib import Path
from streamlit.testing.v1 import AppTest

app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=45)
app.run()
assert not app.exception, app.exception
app.button[0].click().run()
assert not app.exception, app.exception
assert not app.error, app.error
assert len(app.dataframe) == 1
assert len(app.session_state["run"]["result"]["report"]["methods"]) == 3
app.slider[0].set_value(350).run()
assert any("Controls changed" in item.value for item in app.warning)
app.button[0].click().run()
assert not app.exception and not app.error
assert app.session_state["run"]["config"].max_chars == 350
app.button[1].click().run()
assert not app.exception and not app.error
assert len(app.success) == 0  # No generated answer is represented as a quality success.
app.radio[0].set_value("Boundary teaching case").run()
app.button[0].click().run()
assert not app.exception and not app.error
assert len(app.session_state["run"]["documents"]) == 1
assert len(app.session_state["run"]["result"]["report"]["methods"]["fixed"]["questions"]) == 1
app.text_area[0].set_value("not JSON").run()
app.button[0].click().run()
assert app.error
assert "run" not in app.session_state
print("UI checks passed: initial state, comparison, stale controls, rerun, offline retrieval, teaching-case selection, failed-run cleanup")
