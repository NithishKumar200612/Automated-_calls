"""Live TTS helper for speaking dynamic confirmation details via gTTS + ffmpeg."""
import os
import subprocess
import tempfile


def make_dynamic_wav(text, out_wav_path):
    """Generate an 8 kHz mono 16-bit PCM WAV for text; return True on success."""
    try:
        from gtts import gTTS

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_mp3 = os.path.join(tmpdir, "tts.mp3")
            gTTS(text, lang="en").save(tmp_mp3)
            subprocess.run(
                [
                    "ffmpeg", "-y", "-i", tmp_mp3,
                    "-ar", "8000", "-ac", "1", "-acodec", "pcm_s16le",
                    out_wav_path,
                ],
                check=True,
                capture_output=True,
            )
        return os.path.isfile(out_wav_path)
    except Exception:
        return False
