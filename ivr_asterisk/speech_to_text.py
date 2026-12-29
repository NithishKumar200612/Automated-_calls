#!/var/lib/asterisk/agi-bin/venv/bin/python3
"""Speech-to-Text for the IVR: Vosk, SraVaani, or both for comparison."""
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import wave

# compare = IVR uses Vosk, SraVaani is logged too | vosk | sravaani
DEFAULT_ENGINE = os.environ.get("STT_ENGINE", "compare")
DEFAULT_MODEL_PATH = os.environ.get(
    "VOSK_MODEL_PATH", "/var/lib/asterisk/agi-bin/vosk-model"
)
DEFAULT_AUDIO = "/var/spool/asterisk/monitor/test-recording.wav"
SRAVAANI_URL = "http://127.0.0.1:5005"
COMPARE_LOG = "/var/log/asterisk/stt_compare.log"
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
                parts.append(json.loads(rec.Result()).get("text", "").strip())
        parts.append(json.loads(rec.FinalResult()).get("text", "").strip())
        return " ".join(p for p in parts if p)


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

    with tempfile.TemporaryDirectory() as tmpdir:
        converted = os.path.join(tmpdir, "asterisk-stt.wav")
        subprocess.run(
            ["ffmpeg", "-y", "-i", wav_path, "-ac", "1", "-ar", "16000",
             "-sample_fmt", "s16", converted],
            check=True,
            capture_output=True,
        )
        return _recognize_vosk_wav(converted, model)


def _ask_sravaani(audio):
    req = urllib.request.Request(SRAVAANI_URL, data=audio)
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read().decode("utf-8").lower().strip(" .,?!।")


def _transcribe_sravaani(wav_path):
    with open(wav_path, "rb") as f:
        audio = f.read()
    try:
        return _ask_sravaani(audio)
    except Exception:
        return _transcribe_vosk(wav_path)  # fall back if the server fails


def _log_comparison(audio, vosk_text):
    start = time.time()
    try:
        sv_text = _ask_sravaani(audio)
    except Exception as e:
        sv_text = f"ERROR: {e}"
    try:
        with open(COMPARE_LOG, "a", encoding="utf-8") as log:
            log.write(
                f"{time.ctime()} | vosk: {vosk_text} | sravaani: {sv_text}"
                f" | sravaani_seconds: {time.time() - start:.1f}\n"
            )
    except OSError as e:
        print(f"Could not write compare log: {e}", file=sys.stderr)


def _cli(message):
    message = message.replace('"', "'").replace("\n", " ")
    if sys.stdin.isatty():  # manual test from a terminal
        print(message, file=sys.stderr)
        return
    sys.stdout.write(f'VERBOSE "{message}" 1\n')
    sys.stdout.flush()
    sys.stdin.readline()


def _transcribe_compare(wav_path, model_path=None):
    with open(wav_path, "rb") as f:
        audio = f.read()
    text = _transcribe_vosk(wav_path, model_path)
    _cli(f"Recognised speech VOSK    : {text}")
    start = time.time()
    try:
        sv_text = _ask_sravaani(audio)
    except Exception as e:
        sv_text = f"ERROR: {e}"
    seconds = time.time() - start
    _cli(f"Recognised speech SRAVAANI: {sv_text} ({seconds:.1f}s)")
    try:
        with open(COMPARE_LOG, "a", encoding="utf-8") as log:
            log.write(f"{time.ctime()} | vosk: {text} | sravaani: {sv_text}"
                      f" | sravaani_seconds: {seconds:.1f}\n")
    except OSError as e:
        print(f"Could not write compare log: {e}", file=sys.stderr)
    return text


ENGINES = {
    "vosk": _transcribe_vosk,
    "sravaani": _transcribe_sravaani,
    "compare": _transcribe_compare,
}


def transcribe(wav_path, engine=None, model_path=None):
    """Transcribe a WAV file and return lowercase text."""
    if not os.path.isfile(wav_path):
        return ""
    selected = (engine or DEFAULT_ENGINE).lower()
    if selected not in ENGINES:
        raise ValueError(f"Unknown STT engine '{selected}'. Available: {list(ENGINES)}")
    if selected == "sravaani":
        return _transcribe_sravaani(wav_path)
    return ENGINES[selected](wav_path, model_path=model_path)


if __name__ == "__main__":
    audio_file = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_AUDIO
    eng = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_ENGINE
    print(transcribe(audio_file, engine=eng))
