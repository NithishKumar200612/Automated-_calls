#!/var/lib/asterisk/agi-bin/venv/bin/python3
"""Asterisk AGI: greet/register caller, Vosk STT, stock purchase, appointment, and issue flows."""
import array
import os
import sys
import wave

AGI_DIR = "/var/lib/asterisk/agi-bin"
GREETING_DIR = os.path.join(AGI_DIR, "greeting_module")
RESPONSE_DIR = os.path.join(AGI_DIR, "response_module")
GREETINGS = os.path.join(GREETING_DIR, "greetings")
PROMPTS = os.path.join(RESPONSE_DIR, "prompts")

sys.path.insert(0, AGI_DIR)
sys.path.insert(0, GREETING_DIR)
sys.path.insert(0, RESPONSE_DIR)

from lookup import get_user, normalize
from response import handle_turn
from speech_to_text import transcribe
from tts_live import make_dynamic_wav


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

    # 1. Personalized greeting or new-caller registration offer
    user = get_user(caller_id)
    if user:
        caller_name = user["name"]
        candidate = os.path.join(GREETINGS, normalize(user["phone"]))
        greeting_audio = candidate if os.path.exists(candidate + ".wav") else os.path.join(GREETINGS, "unknown")
        agi_command(f'VERBOSE "AGI: found {caller_name}" 1')
        agi_command(f'SET VARIABLE CALLER_NAME "{caller_name}"')
        play_prompt(greeting_audio)
        play_prompt(os.path.join(PROMPTS, "welcome"))
        state = {"step": "main_menu", "attempt": 0}
    else:
        caller_name = "Unknown"
        agi_command(f'VERBOSE "AGI: unknown caller {caller_id}" 1')
        play_prompt(os.path.join(GREETINGS, "unknown"))
        play_prompt(os.path.join(PROMPTS, "ask_register"))
        state = {"step": "register_ask", "attempt": 0}

    # 2. Record -> Vosk STT -> Multi-turn Response Loop
    turn = 0
    while True:
        rec_base = f"/tmp/ivr_last_{turn}"
        rec_wav = f"{rec_base}.wav"
        if os.path.exists(rec_wav):
            os.remove(rec_wav)

        rec_resp = agi_command(f'RECORD FILE {rec_base} wav "#*" 10000 0 BEEP s=4')
        if "(hangup)" in rec_resp or "result=-1" in rec_resp:
            break

        size, dur, peak = wav_stats(rec_wav)
        text = transcribe(rec_wav)
        res = handle_turn(text, caller_id=caller_id, caller_name=caller_name, state=state)
        state = res.state
        if res.registered_name:
            caller_name = res.registered_name
            agi_command(f'SET VARIABLE CALLER_NAME "{caller_name}"')

        safe_text = text.replace('"', "'")
        agi_command(
            f'VERBOSE "AGI: turn={turn} size={size}B dur={dur}s peak={peak} '
            f'heard=\'{safe_text}\' -> next_step={state.get("step")} prompts={res.prompts}" 1'
        )

        played_tts = False
        if res.tts_text:
            dyn_base = f"/tmp/ivr_dyn_{turn}"
            dyn_wav = f"{dyn_base}.wav"
            if make_dynamic_wav(res.tts_text, dyn_wav):
                play_prompt(dyn_base)
                played_tts = True
                if os.path.exists(dyn_wav):
                    os.remove(dyn_wav)

        if played_tts:
            prompts_to_play = res.prompts
        elif res.fallback_prompts:
            prompts_to_play = res.fallback_prompts
        else:
            prompts_to_play = res.prompts

        for prompt_id in prompts_to_play:
            play_prompt(os.path.join(PROMPTS, prompt_id))

        if res.action == "end":
            break
        turn += 1


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        msg = str(exc).replace('"', "'")
        agi_command(f'VERBOSE "AGI ERROR: {msg}" 1')
