"""Offline Speech-to-Text wrapper using Vosk (with 16 kHz mono resampling via ffmpeg)."""
import json
import os
import subprocess
import tempfile
import wave

from vosk import KaldiRecognizer, Model, SetLogLevel

SetLogLevel(-1)

DEFAULT_MODEL_PATH = os.environ.get(
    "VOSK_MODEL_PATH",
    "/var/lib/asterisk/agi-bin/vosk-model",
)
_MODEL_CACHE = {}


def _get_model(model_path):
    if model_path not in _MODEL_CACHE:
        if not os.path.isdir(model_path):
            raise FileNotFoundError(f"Vosk model directory not found: {model_path}")
        _MODEL_CACHE[model_path] = Model(model_path)
    return _MODEL_CACHE[model_path]


def _read_and_recognize(wav_path, model):
    with wave.open(wav_path, "rb") as wf:
        rec = KaldiRecognizer(model, wf.getframerate())
        parts = []
        while True:
            data = wf.readframes(4000)
            if not data:
                break
            if rec.AcceptWaveform(data):
                text = json.loads(rec.Result()).get("text", "").strip()
                if text:
                    parts.append(text)
        final_text = json.loads(rec.FinalResult()).get("text", "").strip()
        if final_text:
            parts.append(final_text)
        return " ".join(parts).strip()


def transcribe(wav_path, model_path=None):
    """Transcribe a WAV recording to lowercase text using Vosk."""
    if not os.path.isfile(wav_path):
        return ""
    model = _get_model(model_path or DEFAULT_MODEL_PATH)

    with wave.open(wav_path, "rb") as wf:
        needs_convert = (
            wf.getnchannels() != 1
            or wf.getsampwidth() != 2
            or wf.getframerate() != 16000
        )

    if not needs_convert:
        return _read_and_recognize(wav_path, model)

    # Small Vosk models (including en-in-0.4) expect 16 kHz mono 16-bit PCM.
    with tempfile.TemporaryDirectory() as tmpdir:
        resampled = os.path.join(tmpdir, "audio_16k.wav")
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", wav_path,
                "-ar", "16000", "-ac", "1", "-acodec", "pcm_s16le",
                resampled,
            ],
            check=True,
            capture_output=True,
        )
        return _read_and_recognize(resampled, model)

