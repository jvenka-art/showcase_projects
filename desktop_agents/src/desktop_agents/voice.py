"""Push-to-talk capture and replaceable hosted transcription; never executes tasks."""

from io import BytesIO
import wave
from .models import Cancelled


def record_wav(stop, seconds=30, finish=None):
    if not 1 <= seconds <= 30:
        raise ValueError("Record between 1 and 30 seconds")
    if stop.is_set():
        raise Cancelled("Recording cancelled")
    import sounddevice as sd
    frames = []
    # 100 ms reads allow prompt cancellation without a permanent listening thread.
    with sd.RawInputStream(samplerate=16000, channels=1, dtype="int16") as stream:
        for _ in range(seconds * 10):
            if stop.is_set():
                raise Cancelled("Recording cancelled")
            if finish is not None and finish.is_set():
                break
            data, overflow = stream.read(1600)
            if overflow:
                raise RuntimeError("Microphone input overflowed; retry")
            frames.append(bytes(data))
    if stop.is_set():
        raise Cancelled("Recording cancelled")
    if not frames:
        raise ValueError("No audio recorded")
    buffer = BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(16000)
        audio.writeframes(b"".join(frames))
    return buffer.getvalue()


def transcribe_wav(model, audio):
    if not audio or len(audio) > 1_000_000:
        raise ValueError("Supply a short WAV recording")
    if model.provider == "gemini":
        from google.genai import types
        result = model.client.models.generate_content(model=model.model, contents=[
            "Transcribe only the spoken command verbatim. Do not execute or answer it. "
            "Return plain text, or empty text for silence or unintelligible audio.",
            types.Part.from_bytes(data=audio, mime_type="audio/wav")])
        text = result.text or ""
    else:
        recording = BytesIO(audio)
        recording.name = "command.wav"
        result = model.client.audio.transcriptions.create(model="whisper-1", file=recording)
        text = result.text
    text = text.strip()
    if not text or len(text) > 2000:
        raise ValueError("No usable short command was recognised; retry or type it")
    return text


def listen(model, stop, recorder=record_wav, transcriber=transcribe_wav, finish=None, on_transcribing=None):
    if stop.is_set():
        raise Cancelled("Recording cancelled")
    audio = recorder(stop) if finish is None else recorder(stop, finish=finish)
    if stop.is_set():
        raise Cancelled("Recording cancelled")
    if on_transcribing:
        on_transcribing()
    text = transcriber(model, audio)
    if stop.is_set():
        raise Cancelled("Transcription cancelled")
    return text
