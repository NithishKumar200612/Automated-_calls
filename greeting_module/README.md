\# IVR greeting module (person D)



Given a caller ID, returns a WAV greeting for the caller.



\- Format: WAV, 8 kHz, mono, 16-bit (Asterisk-ready)

\- Usage: python greet.py 9876543210  ->  prints the path of the WAV

\- Known number -> "Hello <name>", unknown number -> "Hello and welcome to customer care"

\- Data: users.csv (phone,name). Greetings are pre-made in greetings/ (run: python pregenerate.py)

\- Setup on Ubuntu: sudo apt install ffmpeg python3-venv; python3 -m venv venv; . venv/bin/activate; pip install -r requirements.txt

\- Asterisk note: Playback wants the path WITHOUT the .wav extension, and the asterisk user must be able to read the files

