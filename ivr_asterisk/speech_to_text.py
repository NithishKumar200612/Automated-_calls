#!/opt/vosk-env/bin/python

import os
import wave
import json
import subprocess
from vosk import Model, KaldiRecognizer

AUDIO_FILE = "/var/spool/asterisk/monitor/test-recording.wav"
CONVERTED_FILE = "/tmp/asterisk-stt.wav"
MODEL_PATH = "/opt/vosk-model-small-en-us-0.15"
OUTPUT_FILE = "/var/spool/asterisk/monitor/transcription.txt"

try:
    subprocess.run([
        "/usr/bin/ffmpeg", "-y",
        "-i", AUDIO_FILE,
        "-ac", "1",
        "-ar", "16000",
        "-sample_fmt", "s16",
        CONVERTED_FILE
    ], check=True, stdout=subprocess.DEVNULL,
       stderr=subprocess.DEVNULL)

    model = Model(MODEL_PATH)

    with wave.open(CONVERTED_FILE, "rb") as audio:
        recognizer = KaldiRecognizer(model, audio.getframerate())

        while True:
            data = audio.readframes(4000)
            if not data:
                break
            recognizer.AcceptWaveform(data)

        result = json.loads(recognizer.FinalResult())
        text = result.get("text", "")

    with open(OUTPUT_FILE, "w") as file:
        file.write(text + "\n")

    subprocess.run([
    "/usr/sbin/asterisk", "-rx",
    f"logger verbose 1 Transcription: {text}"
], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

except Exception as error:
    with open(OUTPUT_FILE, "w") as file:
        file.write("ERROR: " + str(error) + "\n")
