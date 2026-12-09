"""Separate owner, watch and scheduled-action component guide."""
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

root = Path(__file__).parent
doc = Document()
section = doc.sections[0]
section.page_width, section.page_height = Inches(8.5), Inches(11)
section.top_margin = section.bottom_margin = section.left_margin = section.right_margin = Inches(1)
for name, size in [("Normal", 12), ("Title", 18), ("Heading 1", 15), ("List Number", 12), ("Caption", 10)]:
    style = doc.styles[name]
    style.font.name, style.font.size, style.font.color.rgb = "Times New Roman", Pt(size), RGBColor(0, 0, 0)
    fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
    for key in list(fonts.attrib):
        fonts.attrib.pop(key)
    for script in ("ascii", "hAnsi", "eastAsia", "cs"):
        fonts.set(qn("w:" + script), "Times New Roman")
    style.paragraph_format.line_spacing = 1.1
    style.paragraph_format.space_after = Pt(6)
for border in doc.styles["Title"].element.xpath("./w:pPr/w:pBdr/w:bottom"):
    border.set(qn("w:val"), "nil")
footer = section.footer.paragraphs[0]
footer.style = "Caption"
footer.add_run("Desktop Agents companion   ")
field = OxmlElement("w:fldSimple")
field.set(qn("w:instr"), "PAGE")
footer._p.append(field)

def p(text, style=None):
    doc.add_paragraph(text, style)

def page(title):
    doc.add_page_break()
    doc.add_heading(title, 1)

p("Agent owners, watches and tasks", "Title")
p("Component guide. 9 December 2026. Implementation review; user acceptance pending.")
doc.add_heading("One owner for each job", 1)
p("Create a named agent such as Morning Documents or Price Watcher, then assign it a job. The owner handles planning, action and checking internally. The app shows owners, job status and feedback. LangGraph's internal planning and verification roles remain implementation details. Owners share serial desktop execution so they do not compete for focus.")
p("The floating play button and system tray icon keep the companion available while the panel is hidden. Click the button to record, then click again to stop and transcribe immediately. Review the transcript in Player before Send Request. Save Note stores text locally without running an action. There is no background listening.")
doc.add_heading("The Tasks pane", 1)
p("Agents creates or edits owner names and instructions. Edit defines a target, criteria and schedule. Jobs lists owner, status and next time; selecting a row shows available results and support questions. Feedback retains alerts, replies and notes, including speech failures. Model, allowed apps/domains, project roots and background controls are in Settings.")
p("Save job always pauses it. Start / Pause enables a schedule or starts a manual job; Run once makes one explicit attempt. Screen monitoring starts only after your explicit action and never automatically resumes after restarting. Closing the panel keeps an enabled watch running in the tray. Exit pauses watches and stops the companion.")
p("Agent replies, alerts and support messages are saved as text, then spoken by ordinary Windows text-to-speech. No generative audio model is used. Mute suppresses future feedback; an existing sentence may finish. The voice adapter can be replaced later without changing job storage.")

page("1. Screen events and spoken alerts")
for text in [
    "Open the target website or productivity app. In Tasks > Agents, create an owner and its instructions. In Edit, create a Watch screen job with that owner and the correct app.",
    "Describe one visible event. For example: read the example price and notify when it falls below 100, or notify when the displayed deployment status becomes Ready. Specify the exact target and meaning of success.",
    "Choose Select screen region and drag around only the relevant content. Selection binds the rectangle to the app window; it does not capture or upload an image. Keep the target on the primary screen.",
    "Choose a condition mode. Above/below requires a numeric threshold. Value changes creates a quiet first baseline. Set an interval of at least 15 seconds and save the paused job.",
    "Press Start / Pause when ready. Only the selected visible region is sent to the configured provider. Hide the panel if desired, while keeping its floating button outside the region."]:
    p(text, "List Number")
p("The model reads the displayed number or status. Python compares numeric values. A newly satisfied condition requires a second fresh observation before the app records and speaks an alert. Condition and threshold alerts remain quiet until the condition resets, then occurs again. Restarting a watch or changing its criteria resets its baseline.")
p("Missing, covered, ambiguous or out-of-bounds windows cause Waiting. The watch also waits while Windows is locked. It does not switch to another application to continue. A window resize or changed title may require reselecting the region. A visual model can misread content and interval sampling can miss short events; this is an observable-screen demonstration, not a continuous market data feed.")

page("2. Daily actions and conversation")
doc.add_heading("Open a document at 08:00", 1)
p("Create an Open document job with an owner, Word/Excel/PowerPoint, an allowed folder and a document path within it. Select daily, 08:00 and the desired timezone, initially Asia/Calcutta. Save, then start the schedule. Opening uses a fixed executable argument list. The runner waits for a matching visible app/document title before reporting complete. This verifies the window, not document content.")
p("For runs after the whole app exits, enable background runner in Settings. This registers a scoped per-user Windows Task Scheduler entry, checking once a minute. Windows must be signed in and unlocked. The runner does not wake or unlock the computer. Late jobs run once when eligible; missed days are not replayed. Closed-app sweeps exclude screen watches. Remove background runner unregisters this config's entry.")
doc.add_heading("Speak to the owner", 1)
p("Select the job's owner/name in the Player dropdown. Record a change such as Move this to 08:30 or Change this threshold to 95, review it, then send. The LLM can update supported fields of this selected job, save a note, answer or request an explicit run. New jobs and region selection still use the form. Check the job after a change; missing essential information should produce a question.")
p("Record during a run requests cancellation before capturing your new speech. The current API call or atomic operation may finish, but later actions stop. Sending waits for the old task to finish stopping. A scheduled job interrupted this way is paused; explicitly start it again when ready. Cancel Request discards unwanted input; Stop Recording submits the audio collected so far for transcription.")
p("Needs Support retains completed work and asks for the missing target, criterion or user action. That job's schedule pauses. Update the job or Settings and retry from the beginning. Spoken feedback and retained text let you respond without losing the earlier report.")

page("3. Architecture, evidence and limits")
for text in [
    "tasks.py owns validated definitions, SQLite claims, schedules, snapshots, notices and alert baselines. task_runner.py selects workflows and records verified or incomplete outcomes. owner_chat.py restricts conversation changes to the selected job.",
    "graph.py coordinates internal LangGraph steps for visual input. screen_watch.py implements read-only observation and fresh confirmation. launching.py opens permitted apps/files; windows.py sends bounded input. Daily document opening is a deterministic open/check path.",
    "overlay.py and tasks_pane.py render the panel. compact.py owns floating/tray controls; region_picker.py selects a rectangle. voice.py captures/transcribes audio; feedback.py speaks saved text. background.py handles closed-app daily scheduling."]:
    p(text)
p("Swap model.ask to change provider, replace capture to change observation sources, or replace the speech adapter for future audio output. Preserve cancellation and completion evidence. Owners are saved configurations, not independent permanent model processes; only visual input jobs use the full LangGraph cycle.")
doc.add_heading("Evidence you can inspect", 1)
p("Automated checks use fake models/tools, temporary stores and synthetic frames. They cover owner assignment, graph retries, cancellation, alert confirmation/reset, selected-job changes, speech delivery and Tk form lifecycle. Native Windows speech synthesis to a temporary WAV was verified. A temporary Windows scheduler registration was previously queried and removed. See VERIFICATION.md for the current count and UI observations.")
p("Hosted live screen monitoring, microphone transcription and an overnight document action remain unverified end to end. No live screen/audio upload or permanent user schedule was activated during this increment. Review acceptance remains pending.")
p("Current Office support opens ordinary documents. General editing, formulas, recorded actions and reusable replay templates need further adapters. Code checks inspect saved text/fingerprints/Python syntax; AI review sends selected source and criteria to the provider, without executing it. Browser/editor launch reports launch_requested, not authenticated app readiness.")
p("Data is local in outputs/tasks.db beside the config. Traces may contain instructions, visible text and findings. Screenshot/audio bytes and API keys are not persisted. Relevant content is sent to the chosen provider only when its workflow explicitly runs. This guide supersedes the earlier Tasks role-assignment description; the developer guide provides installation and library examples.")

output = root / "docs" / "tasks-guide.docx"
output.parent.mkdir(exist_ok=True)
doc.save(output)
print(output)
