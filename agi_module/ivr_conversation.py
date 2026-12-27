#!/var/lib/asterisk/agi-bin/venv/bin/python3
"""Asterisk AGI: greet caller, play welcome prompt, record speech, transcribe with Vosk, and respond."""
import array
import os
import sys
import wave

AGI_DIR = "/var/lib/asterisk/agi-bin"
GREETING_DIR = os.path.join(AGI_DIR, "greeting_module")
RESPONSE_DIR = os.path.join(AGI_DIR, "response_module")
GREETINGS = os.path.join(GREETING_DIR, "greetings")
PROMPTS = os.path.join(RESPONSE_DIR, "prompts")

sys.path.insert(0, GREETING_DIR)
sys.path.insert(0, RESPONSE_DIR)

from intent import detect_intent
from lookup import get_user, normalize
from response import get_response
from stt import transcribe


def agi_command(cmd):
    sys.stdout.write(cmd + "\n")
    sys.stdout.flush()
    return sys.stdin.readline().strip()


def read_agi_env():
    env = {}
    while True:
        line = sys.stdin.readline().strip()
        if line == "":
            break
        if ":" in line:
            key, value = line.split(":", 1)
            env[key.strip()] = value.strip()
    return env


def play_prompt(path_without_ext):
    return agi_command(f"EXEC Playback {path_without_ext}")


def wav_stats(path):
    """Return (size_bytes, duration_sec, peak_amplitude) for a PCM WAV."""
    if not os.path.isfile(path):
        return 0, 0.0, 0
    size = os.path.getsize(path)
    with wave.open(path, "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate() or 8000
        dur = round(frames / rate, 2)
        raw = wf.readframes(frames)
    if not raw or wf.getsampwidth() != 2:
        return size, dur, 0
    samples = array.array("h")
    samples.frombytes(raw)
    peak = max((abs(s) for s in samples), default=0)
    return size, dur, peak


def main():
    env = read_agi_env()
    caller_id = env.get("agi_callerid", "unknown")

    # 1. Personalized greeting from greeting_module
    user = get_user(caller_id)
    greeting_audio = os.path.join(GREETINGS, "unknown")
    if user:
        candidate = os.path.join(GREETINGS, normalize(user["phone"]))
        if os.path.exists(candidate + ".wav"):
            greeting_audio = candidate
        agi_command(f'VERBOSE "AGI: found {user["name"]}" 1')
        agi_command(f'SET VARIABLE CALLER_NAME "{user["name"]}"')
    else:
        agi_command(f'VERBOSE "AGI: unknown caller {caller_id}" 1')

    play_prompt(greeting_audio)

    # 2. Welcome prompt before recording user speech
    play_prompt(os.path.join(PROMPTS, "welcome"))

    # 3. Record -> Vosk STT -> Intent -> Response (with retries)
    attempt = 0
    while True:
        rec_base = f"/tmp/ivr_last_{attempt}"
        rec_wav = f"{rec_base}.wav"
        if os.path.exists(rec_wav):
            os.remove(rec_wav)

        rec_resp = agi_command(f'RECORD FILE {rec_base} wav "#*" 10000 0 BEEP s=4')
        if "(hangup)" in rec_resp or "result=-1" in rec_resp:
            break

        size, dur, peak = wav_stats(rec_wav)
        text = transcribe(rec_wav)
        intent = detect_intent(text)
        prompt_id, action = get_response(text, attempt)
        safe_text = text.replace('"', "'")
        agi_command(
            f'VERBOSE "AGI: rec={rec_wav} size={size}B dur={dur}s peak={peak} '
            f'({rec_resp}) -> heard \'{safe_text}\' -> intent={intent} play={prompt_id}" 1'
        )

        play_prompt(os.path.join(PROMPTS, prompt_id))
        if action == "end":
            break
        attempt += 1


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        msg = str(exc).replace('"', "'")
        agi_command(f'VERBOSE "AGI ERROR: {msg}" 1')

