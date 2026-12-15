# Automated-_calls

Automated customer-care greeting system built with **SIPp**, **Asterisk (PJSIP + AGI)**, and **Python (`gTTS` + `ffmpeg`)**.

## How it works
1. **Caller Simulator (`caller-sim/` — Robin):** SIPp sends SIP `INVITE` calls (`PCMU/8000` over UDP port `5060`) to extension `1001` from known (`9876543210`, `9123456780`, `9000000001`) and unknown (`9111111111`) caller numbers.
2. **Asterisk PBX (`pbx/` & `agi_module/` — Nithish & Vikas):** Asterisk PJSIP receives the call on `:5060` (`ulaw`), routes extension `1001` (`[internal]`) to `AGI(/var/lib/asterisk/agi-bin/caller_lookup.py)`, plays the selected greeting, and hangs up.
3. **AGI Bridge (`agi_module/` — Vikas):** `caller_lookup.py` reads `agi_callerid` from Asterisk over `stdin`, looks up the caller using `greeting_module/lookup.py`, sets `CALLER_NAME`, and runs `EXEC Playback` with the extensionless greeting path.
4. **Lookup & TTS Greetings (`greeting_module/` — Santhosh):** `lookup.py` matches the last 10 digits against `users.csv` (`phone,name`); `tts.py` / `pregenerate.py` generate 8 kHz mono 16-bit PCM WAV files (`"Hello <name>"` or `"Hello and welcome to customer care"` for unknown callers) in `greeting_module/greetings/`.

## Components
- [`caller-sim/README.md`](caller-sim/README.md): SIPp scenarios (`call_csv.xml`, `callers.csv`, `call_9*.xml`, `call_hello.xml`, `call_1001.xml`) and test logs
- `pbx/`: baseline Asterisk sample `pjsip.conf` and `extensions.conf`
- [`agi_module/README.md`](agi_module/README.md): `caller_lookup.py`, working `pjsip_test.conf`, and `extensions_snippet.conf`
- [`greeting_module/README.md`](greeting_module/README.md): `lookup.py`, `tts.py`, `greet.py`, `pregenerate.py`, `users.csv`, and pre-generated `greetings/*.wav`

## Quick Start

### 1. Pre-generate greeting audio (if updating `users.csv`)
```bash
cd greeting_module
sudo apt install ffmpeg python3-venv
python3 -m venv venv && . venv/bin/activate
pip install -r requirements.txt
python pregenerate.py
```

### 2. Deploy AGI + Asterisk configuration
```bash
sudo cp agi_module/caller_lookup.py /var/lib/asterisk/agi-bin/
sudo cp -r greeting_module /var/lib/asterisk/agi-bin/greeting_module
sudo chmod 755 /var/lib/asterisk/agi-bin/caller_lookup.py
sudo chown -R asterisk:asterisk /var/lib/asterisk/agi-bin
```
Apply the sections in `agi_module/pjsip_test.conf` and `agi_module/extensions_snippet.conf` to `/etc/asterisk/pjsip.conf` and `/etc/asterisk/extensions.conf`, then reload:
```bash
sudo asterisk -rx "module reload res_pjsip.so"
sudo asterisk -rx "dialplan reload"
```

### 3. Run caller simulation tests
```bash
cd caller-sim
sipp -sf call_csv.xml -inf callers.csv -s 1001 -l 1 -r 1 -rp 4000 -m 4 -i <my 100.x IP> <target 100.x IP>:5060
```
*(Or trigger a single caller with `sipp -sf call_9876543210.xml -s 1001 -m 1 -i <my 100.x IP> <target 100.x IP>:5060`.)*
