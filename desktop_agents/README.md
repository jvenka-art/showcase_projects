# Desktop Agents companion

A small Windows companion for spoken requests, screen alerts and scheduled work. Each job has one named agent owner. Planning, observation, action and verification stay inside that owner. Multiple owners share a serial desktop runner so they do not compete for focus. The implementation is ready for review; live speech, hosted vision monitoring and an overnight document job still need an end-to-end trial. 

## Install and launch

From the parent ChatGPT folder:

```powershell
.\showcase_projects\.venv\Scripts\python.exe -m pip install -e ./showcase_projects/desktop_agents
.\showcase_projects\.venv\Scripts\python.exe -m desktop_agents.overlay
```

The default launch shows a floating play button and tray icon. Its right-click menu opens the panel, pauses all agents, mutes feedback or exits. To open the panel immediately, append --panel. Closing or minimizing the panel returns to the floating control; Exit stops the companion and pauses watches.

For another project, install this folder into its Python environment with pip install. The desktop-agents command starts the UI. Windows, Python 3.11+, Tkinter and an unlocked interactive desktop are required. Importing desktop_agents starts no UI, capture, microphone or API calls.

Gemini reads GEMINI_API_KEY or GOOGLE_API_KEY; OpenAI reads OPENAI_API_KEY. Select provider/model in Settings. Keys remain environment variables. Settings are independent of SQLEmbedder's AI integration. The editable checkout uses launch_config.json. An installed wheel needs external JSON configuration: set DESKTOP_AGENTS_CONFIG, or create desktop-agents.json in the working directory. Relative aliases resolve from the config folder.

## Speak, interrupt and take notes

Click the floating play button to record; click again to stop and immediately start transcription. Capture checks the stop signal every 100 ms, with a 30-second maximum. The panel opens with the transcript for review. Press Send Request to act, or Save Note to store text locally. Typing also works. There is no background listening. Audio stays in memory and goes to the selected provider for transcription.

Cancel Request discards a recording or prevents further actions. Starting a recording during a run requests cancellation before accepting the new speech. An in-flight API call or atomic input operation may finish before cancellation is observed. Sending the new request waits for the previous task to finish stopping. Late completion events cannot overwrite a new recording.

For a job change, select its owner/job in the Player dropdown. Say "Change the threshold to 95" or "Move this to 08:30", review the transcript and send it. The LLM can update supported fields of that selected job, save a note, answer a question or request an explicit run. Missing information should produce a question. Creating a new job and selecting its region still use Tasks.

Replies, alerts and support requests are saved as text and spoken through local Windows System.Speech. This is ordinary text-to-speech after AI text output. Mute in Settings or the compact menu suppresses future feedback; a sentence already being spoken may finish. Test voice queues a generic sentence. Tasks > Feedback retains text if speech fails.

## Create an owner and job

Open Tasks > Agents. Create a name and instructions, such as Price Watcher or Morning Documents. Each owner plans, acts and checks internally. The app lists owners rather than technical roles. Provider/model settings are global in the UI; programmatic AgentProfile objects can override them. Older role profiles remain in history but are hidden from this list.

In Tasks > Edit, enter a name, owner, app and exact instruction. Choose App action, Open document, Watch screen, Check file or Review code. Save job always leaves it paused. Start / Pause enables a schedule or starts a manual job; Run once makes a single attempt. Jobs shows agent, status, next time and retained results. An owner is a saved configuration/workflow, not a separate continuously running model.

## Demonstrate a screen alert

Open the target website or productivity app. Create a Watch screen job, choose its app and describe one observable event, such as a displayed status becoming Ready or a visible price falling below a threshold. Select screen region lets you drag around the relevant content. Selection binds a window/rectangle and does not capture or upload an image.

Choose Condition is met, Value falls below, Value rises above or Value changes. Numeric modes need a threshold. Set an interval of at least 15 seconds, save, then explicitly press Start / Pause when ready to send that region to your provider. Monitoring never resumes automatically after restarting. A started watch continues in the tray while the panel is hidden; Exit pauses it.

Each check asks the model to read the region. Python performs numeric comparisons. A newly matched condition requires a second fresh observation before an alert is saved and spoken. Numeric/condition alerts repeat only after becoming false and then true again. Value changes first establishes a quiet baseline, then confirms each new value. Restarting or changing criteria resets the baseline.

Missing, ambiguous, covered or out-of-bounds windows cause the watch to wait. Locked Windows and regions outside the primary screen also wait. Keep the target visible and the floating control outside the region. Visual reading can be wrong and interval checks can miss brief events. Displayed prices are observations rather than a market data feed.

## Demonstrate a daily document action

Create an Open document job, choose word, excel or powerpoint, a folder inside an allowed project root and the document path within it. Set daily, 08:00 and timezone Asia/Calcutta, for example. Save, then explicitly start the schedule. Fixed executable arguments open the document. Completion requires a visible matching application/document title; failure asks for support. This checks window opening, not document-content correctness.

Enable background runner in Settings for daily actions after the whole app exits. A scoped per-user Windows Task Scheduler entry polls each minute. Windows must remain signed in and unlocked; it does not wake the PC or unlock it. A late eligible task runs once; missed days are not replayed. Screen watches require the active/tray companion and are excluded from closed-app sweeps. Remove background runner unregisters this configuration's entry.

Ordinary .doc/.docx, .xls/.xlsx and .ppt/.pptx opening is supported. General Office editing, formula manipulation, arbitrary test commands and action recording/replay templates remain subsequent requirements. No concrete user document, watch or permanent runner has been configured during development.

## Existing app and code workflows

Say "Open Gmail in Firefox" or "Open Outlook work in Firefox" for configured HTTPS aliases. VS Code can open any existing folder beneath C:/Users/jayar/OneDrive/Documents/ChatGPT, including nested folders. "Open SQL Embedder in VS Code" uses the included alias. Resolved paths must stay within allowed roots. Apps, domains, website aliases, roots and executable overrides are in Settings. Browser/editor opening returns launch_requested, meaning process launch was accepted; it does not claim authenticated mailbox access or workspace readiness.

Check file reads saved UTF-8 source/text, records a SHA-256 fingerprint and checks Python syntax without calling an LLM or executing source. Review code also sends the selected file and criteria to the owner model for findings. Both use VS Code, a project and relative path, with a 100 KB limit. Unsaved buffers are excluded. Reviewed is an assessment, not a passing test suite.

Visual input supports bounded Notepad, Calculator and Paint actions. LangGraph routes START, planner, launch, observer, action, executor, verifier. An incomplete result loops back to observation, up to eight actions. Browser/editor opening ends after planning and launch. These internal steps use structured model calls. They share state and desktop input stays serial. A second call is a check, not an independent guarantee of correctness.

Screenshots stay in memory and go to the configured provider. The input adapter checks foreground process and window bounds; typing and keys are restricted. Use disposable content for demos. Needs Support retains available work and a question/error, then pauses the schedule. Edit the job or Settings and retry from the start. Cancellation and SQLite claims coordinate task-runner processes; a crash is never reported as success.

## Reuse and change the architecture

```python
from desktop_agents import AgentProfile, TaskDefinition, TaskStore

store = TaskStore("my-agent-data/tasks.db")
owner = store.save_profile(AgentProfile(name="Morning Documents"))
job = store.save_task(TaskDefinition(
    title="Daily brief", kind="document", app="word",
    instruction="Open the brief and confirm its window",
    project="C:/my-allowed-project", file="brief.docx",
    agents=[owner.id], schedule="daily", time="08:00",
    timezone="Asia/Calcutta", enabled=False,
))
```

For an explicit attempt, construct Launcher.from_file(config_path), then TaskRunner(store, launcher, launcher.config).run(job.id). Saving definitions does not register or poll schedules. DesktopAgent accepts a HostedModel and WindowsDesktop for visual input jobs. Call cancel() from another thread to stop further actions. Queue callbacks before updating a GUI.

Model replacement: implement ask(role, prompt, schema, frame) and optionally transcribe. Desktop replacement: implement open, capture and execute while preserving Frame dimensions and normalized coordinates. The watch's capture adapter can instead read a dedicated source. Change graph.py for routing/retries, or replace feedback.py for a future audio provider. Keep completion evidence and cancellation when substituting adapters. The watch uses a small observe/confirm function; document opening uses deterministic open/check. Only visual input jobs currently use the full LangGraph cycle.

## File responsibilities

models.py defines typed contracts; providers.py implements hosted AI; graph.py routes internal LangGraph steps; windows.py captures and sends bounded input; launching.py resolves permitted destinations; voice.py captures/transcribes audio. tasks.py owns SQLite definitions, claims, schedules, snapshots, notices and baselines. task_runner.py selects workflows and records outcomes. owner_chat.py changes only a selected job. screen_watch.py handles window targeting, reading and confirmation. feedback.py speaks saved text. overlay.py owns the player/worker queue; tasks_pane.py renders jobs/owners; compact.py owns floating/tray controls; region_picker.py selects a rectangle; background.py handles closed-app scheduling. __init__.py exposes library imports.

Data lives in outputs/tasks.db beside the chosen config. History includes task/profile snapshots, findings and up to 200 trace events per run. Traces can contain instructions and observed text; audio, screenshot bytes and credentials are not stored. Images, audio or reviewed source are transmitted when their workflows explicitly run.

## Verification and current limits

Run the checks from the repository root:

```powershell
.\showcase_projects\.venv\Scripts\python.exe -m unittest discover -s showcase_projects/desktop_agents/tests -q
```

VERIFICATION.md separates automated behavior, actual UI inspection, native speech synthesis, live provider trials and user acceptance. Tests use fake models/tools, temporary stores and synthetic frames. No live screenshot or microphone upload was performed in this increment. Windows speech synthesis to a temporary WAV was verified. A prior temporary scheduler registration was queried and removed; an overnight job has not been demonstrated.

This developer showcase currently uses primary-screen monitoring, one serial task per store and an unlocked Windows session. General Office editing, action recording/replay and a fully voice-created task form need additional adapters. The separate Word developer and Tasks guides explain this current scope. User decisions and acceptance are tracked separately in the showcase root README.
