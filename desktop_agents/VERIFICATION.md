# Desktop Agents verification — 9 December 2026

## Current increment: agent owners and compact companion

This section describes the current implementation. Earlier sections preserve evidence from previous increments; their UI role lists and Office limitations are superseded by this section and the refreshed Word guides. User acceptance is pending.

63 automated checks pass. New coverage includes one owner handling the internal graph roles, hiding historical role profiles, explicit watch startup, fresh alert confirmation, threshold comparisons, condition reset/deduplication, changed-value baselines, unreadable/hidden target waiting, selected-job conversation updates, cancellation before mutation, resetting a baseline after restart/criteria changes, local speech delivery/failure, document-opening verification outcomes, floating/panel lifecycle and ignoring stale completion after recording interrupts work. Model, capture, microphone, launcher and speech tools are mocked in these behavior checks. Actual Tk forms are exercised with temporary data. Compilation and pip check pass. No provider calls or real Windows input are performed by the suite.

A native System.Speech check synthesized a generic sentence into a temporary WAV: 63,152 frames at 22,050 Hz. The file was read and removed, with no sound played, microphone use or AI call. This establishes local speech generation, not audibility on the user's current output device.

Actual UI inspection covered Player, the Jobs list, composite owner form without technical role selection, watch job type/region selection button, alert criteria/interval/save controls, and Settings with Office app choices, voice and background controls. The watch form displays its selected-region upload notice. Closing the panel left the native floating-control window present at 72 by 72 pixels; metadata confirmed this. The borderless control was not exposed by the UI inspection tool for a screenshot or native tray-menu interaction. Those interactions have automated lifecycle coverage and still need user review. A short Cancel Request label clipping found during inspection was fixed by widening Tasks buttons, then visually verified after restarting the final panel.

Screen watches run only after explicit Start/Run once and are paused on a fresh companion launch. They continue while the panel is hidden in the tray, and pause on full Exit. Closed-app background sweeps exclude watches. Existing daily actions can run with the whole app closed only when the scoped Windows runner has separately been enabled, Windows remains signed in/unlocked and credentials are available. No real user watch, document task or permanent background runner was created or enabled.

Agent feedback is text followed by local Windows speech. Owner conversation can change supported fields of the selected job after transcript review. New-job creation and region selection still require the form. Office support opens ordinary Word/Excel/PowerPoint documents and checks a visible matching window title. The document path and window checks are mocked in automated tests; an actual scheduled Office launch is unverified. This does not verify document contents or implement Office editing.

No live screen image or microphone audio was sent to an AI provider during this increment. Hosted vision accuracy, live transcription, spoken alert audibility and an overnight scheduled action remain unverified end to end. The earlier rejected Calculator screenshot test was not retried or bypassed. General Office editing and user-action recording/replay templates remain requested future adapters.

The developer Word guide was refreshed to five pages and the Tasks component guide to four pages. Both were rendered through a new hidden Word instance and every final page inspected. They document current owner workflows, architecture substitution, evidence and limits. Requirements-tested.txt records the installed environment including pystray; the project remains an installable Python library.

## Tasks pane and background runner increment

45 automated checks pass. The new checks cover persistence after reopening, agent-definition snapshots, assignment validation, local/UTC daily times, atomic claims and serialization, pause-on-support, interrupted-owner recovery, file fingerprints/Python syntax, path rejection, stale-file detection, named reviewer execution, specific support questions, cancellation across store instances and actual Tk task/profile forms. Models, microphone and target app tools are mocked in these checks; no selected source text was sent to an AI provider.

Compilation and dependency checks pass. The native Tasks status list, Task Editor, agent list, assignment controls, scrolling and save controls were inspected visually. Named profiles are real saved configurations; deterministic file checks explicitly identify their assigned profile as an owner and do not simulate an AI call. File reviews and app requests use real model adapters when explicitly run with credentials.

A real temporary Windows runner was registered through Task Scheduler XML, queried to confirm InteractiveToken, limited privileges and the expected Python entry point, then removed. A command-line registration attempt initially exposed Windows' 261-character /TR limit; XML registration fixed it. This verifies installation/removal, not an overnight scheduled AI/desktop run. Registration used an empty temporary task store; no recurring user task remains enabled. Closed-player runs require signed-in, unlocked Windows. The background worker defers to the open player, and run claims prevent overlapping tasks in the shared store.

Cancellation can be requested through the store for a task started in another process. Needs Support retains available results/trace and pauses scheduling; retry starts a fresh run. Support is displayed in the app, without email/push delivery. Interrupted process claims are marked interrupted and paused, never successful. Ordinary scheduler/process time limits can still interrupt a long run before its in-memory trace is saved.

The separate four-page docs/tasks-guide.docx was generated, rendered and visually inspected. The existing developer guide covers the player; the Tasks guide adds the new component responsibilities and limitations. User acceptance remains pending. Voice-only automatic task-field extraction, action-recording/replay templates and Office adapters are explicitly not implemented; the latter two are recorded next requirements. No concrete real file/verification criterion/time was supplied, so no real daily task was created.

## Compilation and packaging

Python 3.14.7 on Windows. Editable installation into `showcase_projects/.venv` succeeded. Source compilation and `pip check` passed. The console entry point and module launcher are provided. Installed versions are recorded in requirements-tested.txt; it includes shared showcase dependencies. Importing desktop_agents does not launch an app, capture a screen or call a provider.

## Automated behaviour

Seven tests pass against the real LangGraph runtime with a fake model and desktop: agent-role order and completion; verifier-triggered retry; bounded incomplete status; cancellation before launch; cancellation during a model call preventing input; rejection of unsupported apps/actions/coordinates/keys/text; and propagation of desktop errors with lock release. These verify orchestration and contracts, not real vision quality or actual Windows input.

## Actual UI inspection

The floating Tkinter window was launched and visually inspected. It displays provider/model controls, an instruction textbox, Run, Stop, Export trace, status and an agent log. Initial Windows launch flags minimized the window; a startup restore callback corrected visibility. Older test overlay instances were closed, leaving the current window available for review. Live Run was not clicked pending the permission described below. Export-dialog and live Stop interactions remain unverified.

## Live execution and providers

The live Calculator/Gemini test was requested but automatic approval review rejected execution because it combines desktop control with screenshot transmission to an external provider. It judged the general development request insufficient authorization for that specific disclosure/task. A user permission request for calculating 12 + 7 and sending Calculator-window screenshots to Gemini is pending. The rejected command was not run, and no workaround was used.

Consequently, real Windows app launch/capture/input and multimodal structured-output calls are not yet verified end to end. The Gemini key worked for text/embeddings in project 1; that does not prove this project's vision-agent path. OpenAI remains unverified because its key was not visible in the development process. Window targeting, timing, DPI and modern app process names require the live test before this can be described as a verified desktop demonstration.

## Documentation

A separate Word developer guide covers launch instructions, architecture, each source file's responsibility, library integration, model/desktop substitution, cancellation, limitations and troubleshooting. Rendered through hidden Word and visually inspected. Internal renders, environments and build metadata are ignored by source control. The README is the maintained source for guide generation.

## Acceptance and remaining work

## Audio-first player redesign

The user requested a jukebox-like audio-first interface, Cancel Request naming, settings in a separate tab and immediate recording submission. overlay.py now owns Player, Settings and Activity tabs, recording progress and worker event handling. voice.py accepts a finish event separate from cancellation. Stop Recording returns the audio collected so far and immediately begins transcription; Cancel Request discards the request. Capture checks finish every 100 ms, up to a 30-second maximum. Network latency remains separate.

Settings supports provider/model, enabled apps, website aliases, allowed domains (including subdomains), project roots/aliases and executable overrides. Save persists validated configuration, blocked during active requests. graph.py enforces the app choice before any launch; launching.py enforces domains before browser launch. Existing project-root containment remains in effect.

25 automated tests pass, including early recording finish yielding a short WAV with a fake microphone, cancellation precedence, queue-level transcript suppression, settings persistence, rejecting saves during recording, disabled visual apps and lookalike domains. Hidden Tk tests use fake voice/model services and temporary configs. Compilation passes. Real Player, Settings fields/scrolling and Save Settings visibility were inspected; the default layout was compacted after a first visual check caught low buttons. The request controls now fit the display. No live microphone recording or hosted speech request was performed. The updated separate Word guide is rendered and inspected page by page; user acceptance is pending.

## Voice, Firefox and VS Code extension

The user requested voice input, mail-site opening and access to any project folder under Documents/ChatGPT. Implemented Record 8s with in-memory WAV capture, provider transcription and transcript review before Run. No background listening. The new launcher supports Gmail, personal Outlook and work Outlook; project paths resolve under the configured ChatGPT root. The browser/editor branch ends after fixed-argument process launch and never invokes screen capture/input tools. Its status is launch_requested, not verified page/project completion.

All 17 automated tests pass, including the original seven checks plus fixed Firefox arguments, nested and absolute folder paths, traversal/missing-folder rejection, unsafe URL rejection, no screenshot tool calls in the launch graph, and cancellation before recording, before upload and after transcription. Microphone and transcription are mocked. Compilation and pip dependency checks pass. sounddevice 0.5.6 is installed. Actual executable/path/argument checks pass with normal permissions for both Firefox and Code.exe. The sandbox alone falsely reported Code.exe unavailable; no OS settings were changed.

The Word guide was updated to five pages and every page rendered and visually inspected. The updated overlay was visually inspected with Record 8s and the config field visible. The launch-only adapter was then exercised for Gmail in Firefox and SQL Embedder in VS Code: both returned launch_requested, and native window titles showed Gmail and the SQLEmbedder editor. This is not a claim of authenticated mailbox access or full workspace readiness. Live microphone capture/transcription and LLM-based voice routing remain unverified. No microphone audio or browser/editor screen content was sent to a provider during this extension's checks. The earlier rejected screenshot-agent test remains separate and pending.

Project 1 was accepted by the user. Project 2 implementation is reviewable but user acceptance and the live test are pending. Project 3 is not started, following the agreed review gate between projects. Current scope is one allowed application per task, primary-monitor screenshots and bounded serial input; it is not a general unrestricted desktop automation framework.
