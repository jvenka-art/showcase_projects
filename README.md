# Python architecture showcases

A showcase of AI product innovation and end-to-end execution, featuring Screen Worker AI for intelligent screen-based workflow automation and Semantic Chunking Checker for evaluating semantic segmentation in RAG pipelines. Bridging AI engineering, product strategy and technical program leadership.

# Overview
- Python business logic, LangGraph orchestration and multiple agents shown where useful.
- Exposed architectural choices so a presenter can change them and compare results.
- Implemented each project as a batch
- Desktop control is an installable library with a floating instruction textbox but under development.

# Tasks and Direction
- Desktop extension: the user requested voice commands, Firefox opening mail sites (Gmail/Outlook), and VS Code opening any existing nested folder. The current implementation uses push-to-talk, transcript review and a launch-only branch for those apps. Live speech acceptance is pending.
- Latest desktop UI direction: audio-first jukebox-style Player; request cancellation labelled Cancel Request; separate Stop Recording to finish capture and start transcription immediately; settings moved to a Settings tab. Implemented for review, not yet user-accepted.
- Tasks direction: create persistent named agents and task assignments; show status/history; run daily even with the player closed; retain partial work and ask for user support when blocked. The first Tasks increment implements this for currently supported apps and read-only VS Code file checks/reviews. User acceptance is pending.
- Latest companion decisions: one named agent owns a job and performs planning, action and verification internally. Show owners and job status without listing internal roles as agents. Use a floating play button plus tray icon. Screen watches start explicitly and never resume automatically after restarting. Speak saved AI text through ordinary Windows text-to-speech.
- The current companion increment adds visible-region watches, confirmed alerts, selected-owner voice changes and ordinary Word/Excel/PowerPoint document opening with window-title checks. User acceptance remains pending.
- Further user requirements: record user actions as reusable templates and support broader voice-driven Office editing. Recording/replay and general Office editing need subsequent adapters.

## Implementation sequence

1. `rag_chunking_lab`: accepted by the user on 9 December 2026. PDF extraction → interchangeable chunkers → embeddings → retrieval → evaluation → optional LLM interpretation.
2. `desktop_agents`: current implementation/review increment. Floating/tray audio companion → one owner per job → internal LangGraph steps or typed workflow → replaceable Windows/model/speech adapters. User acceptance pending.
3. `ingestion_explorer` (planned and in UI finalization): batch S3 → Snowflake COPY; streaming S3 record publisher → Kinesis Data Streams → Firehose → Snowflake. UI must distinguish simulated events, accepted stream records and confirmed Snowflake rows. Not implemented or accepted yet.

The cloud project follows desktop-project review. Each project has its own Word guide. Proposals and acceptance are recorded separately.

## Standalone checkout

Run project commands from the parent ChatGPT folder. Former SQLEmbedder-root references in Word guides now refer to this parent folder. Both projects share the ignored .venv. Git history is local until a remote is configured.
