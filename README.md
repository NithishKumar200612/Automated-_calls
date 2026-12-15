# Automated-_calls

## IVR greeting module

Given a caller ID, this module returns a WAV greeting for the caller.

**Location:** `greeting_module/`

### What it does

- Known number: plays "Hello `<name>`"
- Unknown number: plays "Hello and welcome to customer care"
- Audio format: WAV, 8 kHz, mono, 16-bit (Asterisk-ready)

### Usage

Run this to get the path of the greeting file:

`python greet.py 9876543210`

### Data

- `users.csv` holds the customers (columns: `phone,name`)
- Greetings are pre-made in `greetings/`
- To regenerate them, run `python pregenerate.py`

### Setup on Ubuntu

`sudo apt install ffmpeg python3-venv`

`python3 -m venv venv`

`. venv/bin/activate`

`pip install -r requirements.txt`

### Asterisk notes

- `Playback` wants the path **without** the `.wav` extension.
- The `asterisk` user must be able to read the files.
