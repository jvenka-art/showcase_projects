"""Local Windows text-to-speech for saved AI text; no generative audio model."""

import os
from pathlib import Path
import subprocess
import threading


def speak_text(text, wav_path=None, runner=subprocess.run):
    if not text.strip() or len(text) > 2000:
        raise ValueError("Use a short feedback message")
    script = ("Add-Type -AssemblyName System.Speech; "
              "$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
              "try { if ($env:DESKTOP_AGENTS_WAV) { $voice.SetOutputToWaveFile($env:DESKTOP_AGENTS_WAV) }; "
              "$voice.Speak($env:DESKTOP_AGENTS_SPEECH) } finally { $voice.Dispose() }")
    env = dict(os.environ, DESKTOP_AGENTS_SPEECH=text, DESKTOP_AGENTS_WAV=str(wav_path or ""))
    executable = Path(os.environ.get("SystemRoot", "C:/Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    return runner([str(executable), "-NoProfile", "-NonInteractive", "-Command", script],
                  env=env, shell=False, capture_output=True, timeout=60, check=True,
                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


class Feedback:
    def __init__(self, store, enabled=lambda: True, speaker=speak_text):
        self.store, self.enabled, self.speaker = store, enabled, speaker
        self.stop = threading.Event()

    def deliver_one(self):
        if not self.enabled():
            return False
        notice = self.store.claim_notice()
        if not notice:
            return False
        try:
            self.speaker(f"{notice['title']}. {notice['message']}"[:1900])
            self.store.finish_notice(notice["id"], "spoken")
        except Exception:
            self.store.finish_notice(notice["id"], "speech_failed")
        return True

    def start(self):
        def work():
            while not self.stop.wait(.5):
                try:
                    self.deliver_one()
                except Exception:
                    pass  # Saved feedback stays visible if local speech/storage is unavailable.
        threading.Thread(target=work, daemon=True).start()
