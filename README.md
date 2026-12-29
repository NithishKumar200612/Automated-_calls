# Automated-_calls

Reproducible customer-care IVR system built with **Linphone / SIPp**, two **Asterisk (PJSIP + AGI)** servers, **Vosk (Speech-to-Text)**, and **Python (`gTTS` + `ffmpeg`)**.

When a customer dials extension `1001`, the **Carrier Asterisk** routes the call to the **IVR Asterisk**, which runs `ivr_conversation.py`: it greets known callers (or offers voice registration to new callers), records and transcribes speech offline with **Vosk**, runs multi-turn flows for **stock purchases**, **appointment booking**, and **issue reporting** with live `gTTS` read-back confirmation and SQLite/CSV persistence, and closes politely.

## Architecture

```text
VM 1: Caller (<CALLER_IP>)             [Linphone AppImage or caller-sim/ SIPp]
  │  SIP INVITE (To: 1001, From: <caller_number>, PCMU/ulaw, UDP :5060)
  ▼
VM 2: Carrier Asterisk (<CARRIER_IP>)  [carrier_asterisk/]
  │  Routes 1001 over SIP trunk to IVR Asterisk
  ▼
VM 3: IVR Asterisk (<IVR_IP>)          [ivr_asterisk/ + agi_module/ + greeting_module/ + response_module/]
  │  Runs AGI(/var/lib/asterisk/agi-bin/ivr_conversation.py)
  ▼
IVR Conversation Flow (inside AGI)
  ├─ 1. Known caller -> greeting WAV + welcome.wav
  │     New caller   -> unknown.wav + ask_register.wav -> ask_name.wav -> save to users.csv & <phone>.wav -> how_can_i_help.wav
  ├─ 2. Record caller speech (BEEP, stops on #/* or 4 s silence) -> Vosk STT (en-in)
  └─ 3. Multi-turn state machine:
        ├─ Stock purchase -> ask stock -> ask qty -> live gTTS read-back + yes/no -> save to ivr.db & stock_orders.csv
        ├─ Appointment    -> ask day -> ask time -> live gTTS read-back + yes/no -> save to ivr.db & appointments.csv
        ├─ Issue report   -> ask description -> save to ivr.db & issues.csv
        └─ Anything else? -> loop to another service or polite goodbye
```

## Repository Structure

- `scripts/` — One-shot Ubuntu setup scripts (`setup_ivr.sh`, `setup_carrier.sh`, `setup_caller.sh`)
- `carrier_asterisk/` — Carrier Asterisk #1 config templates (`pjsip.conf`, `extensions.conf`)
- `ivr_asterisk/` — IVR Asterisk #2 config templates (`pjsip.conf`, `extensions.conf`), pluggable STT module (`speech_to_text.py` supporting `vosk`, `sravaani`, or `compare` mode), and SraVaani HTTP server (`server.py`, `requirements-sravaani.txt`)
- `agi_module/` — Asterisk AGI scripts (`ivr_conversation.py` full flow, `caller_lookup.py` greeting-only)
- `greeting_module/` — Customer CSV (`users.csv`), phone lookup (`lookup.py`), TTS generator (`tts.py`, `greet.py`, `pregenerate.py`, `requirements.txt`), and pre-generated 8 kHz mono 16-bit PCM WAV files (`greetings/*.wav`)
- `response_module/` — Keyword intent detector (`intent.py`), spoken-number/name/day/time parsers (`parsers.py`), SQLite + CSV persistence (`storage.py`), live confirmation TTS (`tts_live.py`), state machine (`response.py`), and pre-generated 8 kHz mono WAV prompts (`prompts/*.wav`)
- `caller-sim/` — SIPp XML call scenarios (`call_csv.xml`, `callers.csv`, `call_9*.xml`, `call_hello.xml`, `call_1001.xml`) and local loopback logs

## Test Caller Mapping

| Caller Number | Customer Name | Greeting Played | Audio File |
| --- | --- | --- | --- |
| `9876543210` | Priya | `"Hello Priya"` | `greetings/9876543210.wav` |
| `9123456780` | Arun | `"Hello Arun"` | `greetings/9123456780.wav` |
| `9000000001` | Sandy | `"Hello Sandy"` | `greetings/9000000001.wav` |
| `9111111111` (or any unlisted number) | Unknown | `"Hello and welcome to customer care"` | `greetings/unknown.wav` |

---

## Step 1: Prepare the 3 Machines & Note Their IPs

You can run all 3 roles on **one PC using 3 Ubuntu VMs** (recommended: Ubuntu 22.04 or 24.04 Desktop/Server; ~2 GB RAM per VM), or on 3 separate Linux machines.

### Option A: 3 VirtualBox VMs on One Machine (Recommended)
1. In VirtualBox, attach all 3 VMs to the same reachable network:
   - **Bridged Adapter** (each VM gets a LAN IP from your router), **or**
   - **NAT Network** (create one in VirtualBox **File -> Tools -> Network Manager -> NAT Networks** and attach all 3 VMs so they get local IPs and internet access for `apt`).
2. Boot all 3 VMs, clone this repository on each VM (`git clone <REPO_URL>`), and run `hostname -I` inside each VM to record its IP:
   - `<CALLER_IP>` — VM 1 (Caller: Linphone + SIPp)
   - `<CARRIER_IP>` — VM 2 (Carrier Asterisk)
   - `<IVR_IP>` — VM 3 (IVR Asterisk + AGI + Greeting Module)
3. Verify connectivity with `ping <TARGET_IP>` between the VMs.

*(Tip: To save RAM on a Windows host, you can run only **2 Ubuntu VMs** for Carrier + IVR and install Linphone directly on Windows.)*

### Option B: Separate Machines over LAN or VPN / Cloudflare WARP
Connect all 3 machines to the same LAN or VPN/WARP, get each machine's reachable IP (`hostname -I` or VPN interface IP), and use those same 3 values for `<CALLER_IP>`, `<CARRIER_IP>`, and `<IVR_IP>` below.

---

## Step 2: Set Up VM 3 — IVR Asterisk + AGI + Greeting Module

### Automated Setup (Recommended)
Run inside the cloned repo on VM 3:
```bash
chmod +x scripts/*.sh
sudo ./scripts/setup_ivr.sh --carrier-ip <CARRIER_IP> --caller-ip <CALLER_IP>
```
- **With SraVaani alongside Vosk (`compare` mode):** Pass `--with-sravaani` (plus `--hf-token <HF_TOKEN>` after accepting `ARTPARK-IISc/SraVaani-1.5` on Hugging Face), or answer `y` when prompted.
- **Vosk-only (lighter VM):** Pass `--no-sravaani` or press Enter at the SraVaani prompt.
- *(To update an already-configured IVR machine, run `git pull origin main && sudo ./scripts/setup_ivr.sh`—existing `users.csv`, `greetings/`, `ivr.db`, and CSV logs are preserved.)*

### What It Installs & Configures (Manual Reference)
1. Installs `asterisk`, `python3`, `python3-venv`, `ffmpeg`, `curl`, and `unzip`.
2. Creates `/var/lib/asterisk/agi-bin/venv` with `vosk` and `gTTS` installed and downloads `vosk-model-small-en-in-0.4` into `/var/lib/asterisk/agi-bin/vosk-model`.
3. Copies `agi_module/*.py`, `ivr_asterisk/speech_to_text.py`, `ivr_asterisk/server.py`, `ivr_asterisk/requirements-sravaani.txt`, `greeting_module/`, and `response_module/` to `/var/lib/asterisk/agi-bin/`, sets `chmod 755` on the scripts, and sets ownership to `asterisk:asterisk`.
4. *(If SraVaani is enabled)* Creates `/var/lib/asterisk/agi-bin/sravaani-venv`, installs `requirements-sravaani.txt`, stores `HF_TOKEN` in `/etc/default/sravaani`, and starts `sravaani.service` on `127.0.0.1:5005`.
5. Replaces `<CARRIER_IP>,<CALLER_IP>` in `ivr_asterisk/pjsip.conf` and copies `ivr_asterisk/pjsip.conf` and `ivr_asterisk/extensions.conf` to `/etc/asterisk/`.
6. Opens UDP `5060` and `10000:20000` if `ufw` is active, then restarts `asterisk`.

*(Default `STT_ENGINE` in `speech_to_text.py` is `compare`—Vosk drives the call and SraVaani is logged in parallel to `/var/log/asterisk/stt_compare.log`. Test standalone on any WAV: `/var/lib/asterisk/agi-bin/venv/bin/python3 /var/lib/asterisk/agi-bin/speech_to_text.py /tmp/ivr_last_0.wav`.)*

### Optional: Regenerate Greeting WAVs After Editing `users.csv`
Pre-generated WAV files are already committed in `greeting_module/greetings/`. If you add or edit rows in `greeting_module/users.csv` (`phone,name`):
```bash
cd greeting_module
python3 -m venv venv
. venv/bin/activate
pip install -r requirements.txt
python pregenerate.py
```
Then re-run `sudo ./scripts/setup_ivr.sh ...` (or copy the updated `greeting_module/` to `/var/lib/asterisk/agi-bin/`).

---

## Step 3: Set Up VM 2 — Carrier Asterisk

### Automated Setup (Recommended)
Run inside the cloned repo on VM 2:
```bash
chmod +x scripts/*.sh
sudo ./scripts/setup_carrier.sh --carrier-ip <CARRIER_IP> --ivr-ip <IVR_IP> --caller-ip <CALLER_IP>
```
*(Or run `sudo ./scripts/setup_carrier.sh` to auto-detect `<CARRIER_IP>` and prompt for `<IVR_IP>` and `<CALLER_IP>`.)*

### What It Installs & Configures (Manual Reference)
1. Installs `asterisk`.
2. Replaces `<CARRIER_IP>`, `<IVR_IP>`, and `<CALLER_IP>` in `carrier_asterisk/pjsip.conf` and copies `carrier_asterisk/pjsip.conf` and `carrier_asterisk/extensions.conf` to `/etc/asterisk/`.
3. Opens UDP `5060` and `10000:20000` if `ufw` is active, then restarts `asterisk`.
4. Registers customer endpoints `9876543210`, `9123456780`, `9000000001`, and `9111111111` (for Linphone, matched by username first via `endpoint_identifier_order=username,ip,anonymous`) plus `[caller-sipp-ip]` (for unregistered SIPp calls from `<CALLER_IP>`).

---

## Step 4: Set Up VM 1 — Caller VM (Linphone + SIPp)

Install SIPp and AppImage support (`libfuse2` / `libfuse2t64`) on VM 1:
```bash
chmod +x scripts/*.sh
sudo ./scripts/setup_caller.sh --carrier-ip <CARRIER_IP>
```

### Option A: Linphone Softphone (Recommended for Live Audio Testing)
Linphone is installed via the official AppImage from the web (not `apt`):
1. Download the Linux **Linphone Desktop AppImage** from `https://www.linphone.org/technical-corner/linphone`.
2. Make it executable and launch it:
   ```bash
   chmod +x Linphone-*.AppImage
   ./Linphone-*.AppImage
   ```
   *(Make sure `sipp` is not running when launching Linphone so UDP port `5060` is free.)*
3. Click **I already have an account -> Use a SIP account** (Third-party SIP) and enter:
   - **Username:** `9876543210` *(or `9123456780`, `9000000001`, `9111111111`)*
   - **SIP Domain:** `<CARRIER_IP>`
   - **Transport:** `UDP`
   - **Password:** any text (e.g., `1234` — no password is enforced on the carrier test accounts)
4. Verify the account status turns **green / Connected**.
5. Under **Preferences -> Audio -> Codecs**, ensure **`PCMU`** (`ulaw`) is enabled.
6. Dial **`1001`** (or `sip:1001@<CARRIER_IP>`):
   - **New caller registration (`9111111111`):**
     1. Hears `"Hello and welcome to customer care"`, then `"It looks like you're a new caller. Would you like to register your name with us? Please say yes or no."`
     2. Say `"yes"` -> `"Great! Please tell me your full name after the beep."` -> say e.g. `"My name is Rahul"`.
     3. Saves `9111111111,Rahul` to `/var/lib/asterisk/agi-bin/greeting_module/users.csv`, creates `greetings/9111111111.wav`, plays `"Welcome, Rahul! You are now registered. How can I help you today?"`, and continues into the main menu! (Next time `9111111111` calls, it greets `"Hello Rahul"` directly.)
   - **Stock purchase demo:**
     1. Say `"I want to buy stock"` -> `"Sure, I can help you buy stock. Which stock would you like to buy?"` -> say e.g. `"Reliance"`.
     2. `"Got it. How many shares would you like to buy?"` -> say e.g. `"twenty five"`.
     3. Live read-back `"You asked to buy 25 shares of Reliance. Please say yes to confirm, or no to cancel."` -> say `"yes"` -> saved to `ivr.db` & `stock_orders.csv` -> `"Your stock order has been placed. Can I help you with anything else?"`
   - **Appointment booking demo:**
     1. Say `"I want to book an appointment"` -> `"Sure, I can book an appointment. What day would you like to come in?"` -> say e.g. `"Monday"`.
     2. `"Got it. What time works best for you?"` -> say e.g. `"10 AM"`.
     3. Live read-back `"You asked to book an appointment on Monday at 10 AM. Please say yes to confirm, or no to cancel."` -> say `"yes"` -> saved to `ivr.db` & `appointments.csv` -> `"Your appointment has been booked. Can I help you with anything else?"`
   - **Issue / complaint reporting demo:**
     1. Say `"I have an issue"` -> `"I'm sorry you're having trouble. Please describe the problem."` -> describe the issue.
     2. Saved to `ivr.db` & `issues.csv` -> `"Your complaint has been recorded. Can I help you with anything else?"`
   - **Unclear speech:** Retries up to 2 times (`not_understood.wav`), then plays `goodbye_fallback.wav`.

### Option B: SIPp Automated Call Simulation
Run from inside `caller-sim/`:
- **All 4 numbers sequentially (1 call at a time, 4 s apart):**
  ```bash
  cd caller-sim
  sipp -sf call_csv.xml -inf callers.csv -s 1001 -l 1 -r 1 -rp 4000 -m 4 -i <CALLER_IP> <CARRIER_IP>:5060
  ```
- **Single caller number at a time (`9876543210`, `9123456780`, `9000000001`, or `9111111111`):**
  ```bash
  sipp -sf call_9876543210.xml -s 1001 -m 1 -i <CALLER_IP> <CARRIER_IP>:5060
  ```
- **Authenticated `1001` direct test (if `auth=auth1001` is enabled on IVR Asterisk):**
  ```bash
  sipp -sf call_hello.xml -s 1001 -au 1001 -ap <PASSWORD> -m 1 -i <CALLER_IP> <IVR_IP>:5060
  ```

---

## Step 5: Verify & Troubleshoot

Open the Asterisk console on both servers (`sudo asterisk -rvvv`) while placing a call to `1001`:
- **Carrier Asterisk (VM 2)** prints:
  `Carrier: 9876543210 dialled 1001` -> `Dial("PJSIP/1001@ivr-trunk,30")`
- **IVR Asterisk (VM 3)** prints:
  `Incoming call from 9876543210` -> `AGI: found Priya` -> `AGI: turn=0 ... heard='i want to buy stock' -> next_step=stock_name ...`.
- **Inspect Vosk vs. SraVaani comparison log and SraVaani server status on VM 3:**
  ```bash
  cat /var/log/asterisk/stt_compare.log
  sudo journalctl -u sravaani -n 30
  ```
- **Inspect saved orders, appointments, issues, and registered users on VM 3:**
  ```bash
  cat /var/lib/asterisk/agi-bin/response_module/stock_orders.csv
  cat /var/lib/asterisk/agi-bin/response_module/appointments.csv
  cat /var/lib/asterisk/agi-bin/response_module/issues.csv
  cat /var/lib/asterisk/agi-bin/greeting_module/users.csv
  ```

### Common Issues
- **Linphone says `"no AOR"` or fails registration:** Check `sudo asterisk -rx "pjsip show endpoints"` on VM 2. Ensure `endpoint_identifier_order=username,ip,anonymous` is loaded under `[global]` and your Linphone **Username** matches one of `9876543210`, `9123456780`, `9000000001`, or `9111111111`.
- **Call connects but no audio in Linphone:** Enable `PCMU` in Linphone codecs, verify `ufw` allows UDP `10000:20000` on VM 2 & VM 3, and confirm VM audio output works in Ubuntu Sound Settings.
- **`403 Forbidden` between Carrier and IVR Asterisk:** Confirm VM 3's `/etc/asterisk/pjsip.conf` has `match=<CARRIER_IP>` under `[1001-by-ip]` and no `auth=auth1001` under `[1001]`.
- **SIPp aborts with port bind error:** Close Linphone before running `sipp` (or add `-p 5062` to `sipp`).

---

## Moving to a Real Phone Number (Production)
- Replace **Carrier Asterisk** (`carrier_asterisk/`) with a real SIP trunk + DID number from a VoIP/telecom provider.
- Host **IVR Asterisk** on a public IP (UDP `5060` and RTP `10000–20000` open), set `type=identify` in `ivr_asterisk/pjsip.conf` to the provider's SIP trunk IPs, and match the DID number in `ivr_asterisk/extensions.conf`.
- `greeting_module/lookup.py` normalizes incoming caller IDs to their last 10 digits, so country codes (e.g. `+91`) match `users.csv` automatically.
