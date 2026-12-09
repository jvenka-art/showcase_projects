"""Native speech check writes a temporary WAV; does not play sound or use AI."""
from pathlib import Path
from tempfile import TemporaryDirectory
import wave
from desktop_agents.feedback import speak_text

if __name__ == "__main__":
    with TemporaryDirectory(prefix="desktop-agents-speech-") as folder:
        output = Path(folder) / "feedback.wav"
        speak_text("Desktop agent feedback is ready.", wav_path=output)
        with wave.open(str(output)) as audio:
            assert audio.getnframes() > 0
            print(f"Windows speech synthesis verified: {audio.getnframes()} frames at {audio.getframerate()} Hz")
