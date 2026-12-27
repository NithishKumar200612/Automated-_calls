import os, subprocess
from gtts import gTTS

def make_greeting(name, out_path):
    tmp = out_path + ".tmp.mp3"
    gTTS(f"Hello {name}", lang="en").save(tmp)
    subprocess.run([
        "ffmpeg", "-y", "-i", tmp,
        "-ar", "8000", "-ac", "1", "-acodec", "pcm_s16le",
        out_path
    ], check=True, capture_output=True)
    os.remove(tmp)
    return out_path