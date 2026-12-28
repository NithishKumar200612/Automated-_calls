#!/var/lib/asterisk/agi-bin/venv/bin/python3
"""Pluggable Speech-to-Text module for the IVR (default: Vosk offline)."""
import json
import os
import subprocess
import sys
import tempfile
import wave

DEFAULT_ENGINE = os.environ.get("STT_ENGINE", "vosk")
DEFAULT_MODEL_PATH = os.environ.get(
    "VOSK_MODEL_PATH",
    "/var/lib/asterisk/agi-bin/vosk-model",
)
DEFAULT_AUDIO = "/var/spool/asterisk/monitor/test-recording.wav"
_MODEL_CACHE = {}


def _get_vosk_model(model_path):
    from vosk import Model, SetLogLevel

    SetLogLevel(-1)
    if model_path not in _MODEL_CACHE:
        if not os.path.isdir(model_path):
            raise FileNotFoundError(f"Vosk model directory not found: {model_path}")
        _MODEL_CACHE[model_path] = Model(model_path)
    return _MODEL_CACHE[model_path]


def _recognize_vosk_wav(wav_path, model):
    from vosk import KaldiRecognizer

    with wave.open(wav_path, "rb") as wf:
        rec = KaldiRecognizer(model, wf.getframerate())
        parts = []
        while True:
            data = wf.readframes(4000)
            if not data:
                break
            if rec.AcceptWaveform(data):
                chunk = json.loads(rec.Result()).get("text", "").strip()
                if chunk:
                    parts.append(chunk)
        final_text = json.loads(rec.FinalResult()).get("text", "").strip()
        if final_text:
            parts.append(final_text)
        return " ".join(parts).strip()


def _transcribe_vosk(wav_path, model_path=None):
    model = _get_vosk_model(model_path or DEFAULT_MODEL_PATH)
    with wave.open(wav_path, "rb") as wf:
        needs_convert = (
            wf.getnchannels() != 1
            or wf.getsampwidth() != 2
            or wf.getframerate() != 16000
        )
    if not needs_convert:
        return _recognize_vosk_wav(wav_path, model)

    # Small Vosk models (en-in-0.4 / en-us-0.15) require 16 kHz mono 16-bit PCM.
    with tempfile.TemporaryDirectory() as tmpdir:
        converted = os.path.join(tmpdir, "asterisk-stt.wav")
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", wav_path,
                "-ac", "1", "-ar", "16000", "-sample_fmt", "s16",
                converted,
            ],
            check=True,
            capture_output=True,
        )
        return _recognize_vosk_wav(converted, model)


# Add new STT backends here (e.g. "sarvaani": _transcribe_sarvaani) and set STT_ENGINE.
ENGINES = {
    "vosk": _transcribe_vosk,
}


def transcribe(wav_path, engine=None, model_path=None):
    """Transcribe a WAV file using the active STT backend and return lowercase text."""
    if not os.path.isfile(wav_path):
        return ""
    selected = (engine or DEFAULT_ENGINE).lower()
    if selected not in ENGINES:
        raise ValueError(f"Unknown STT engine '{selected}'. Available: {list(ENGINES)}")
    if selected == "vosk":
        return ENGINES[selected](wav_path, model_path=model_path)
    return ENGINES[selected](wav_path)


if __name__ == "__main__":
    audio = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_AUDIO
    eng = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_ENGINE
    print(transcribe(audio, engine=eng))
