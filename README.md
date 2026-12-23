# Automated-_calls

Automated customer-care IVR greeting system built with **SIPp / Linphone**, a two-tier **Asterisk (PJSIP + AGI)** setup, and **Python (`gTTS` + `ffmpeg`)**.

## Architecture

```text
Customer (SIPp / Linphone)
  │  SIP INVITE (To: 1001, From: <caller_number>, PCMU/ulaw, UDP :5060)
  ▼
Carrier Asterisk (100.96.0.4)        [carrier_asterisk/]
  │  Routes 1001 over SIP trunk to IVR Asterisk
  ▼
IVR Asterisk (100.96.0.3)            [ivr_asterisk/]
  │  Runs AGI(/var/lib/asterisk/agi-bin/caller_lookup.py)
  ▼
Python AGI + Greeting Module         [agi_module/ + greeting_module/]
  │  Looks up caller in users.csv -> returns extensionless WAV path
  ▼
IVR Asterisk -> Customer
     Answers, streams 8 kHz mono greeting WAV (ulaw RTP), and hangs up
```

## Repository Structure

- `caller-sim/` — SIPp 3.7.7 call-simulation scenarios (`call_csv.xml`, `callers.csv`, `call_9*.xml`, `call_hello.xml`, `call_1001.xml`) and local loopback test logs (`*_screen.log`, `*_messages.log`)
- `carrier_asterisk/` — Carrier Asterisk configuration (`pjsip.conf`, `extensions.conf`) simulating a telecom provider that accepts SIPp/Linphone calls and forwards `1001` to the IVR Asterisk
- `ivr_asterisk/` — IVR Asterisk configuration (`pjsip.conf`, `extensions.conf`) receiving calls for `1001` under `[internal]` and invoking the AGI script
- `agi_module/` — Asterisk AGI script (`caller_lookup.py`) and reference config snippets (`pjsip_test.conf`, `extensions_snippet.conf`)
- `greeting_module/` — Customer directory (`users.csv`), phone-number lookup (`lookup.py`), TTS generator (`tts.py`, `greet.py`, `pregenerate.py`, `requirements.txt`), and pre-generated WAV files (`greetings/*.wav`)

## Test Caller Mapping

| Caller Number | Customer Name | Greeting Played | Audio File |
| --- | --- | --- | --- |
| `9876543210` | Priya | `"Hello Priya"` | `greetings/9876543210.wav` |
| `9123456780` | Arun | `"Hello Arun"` | `greetings/9123456780.wav` |
| `9000000001` | Sandy | `"Hello Sandy"` | `greetings/9000000001.wav` |
| `9111111111` (or any unlisted number) | Unknown | `"Hello and welcome to customer care"` | `greetings/unknown.wav` |

- Audio format: WAV, 8 kHz, mono, 16-bit signed PCM (`pcm_s16le`).
- Asterisk `Playback` requires the path **without** the `.wav` extension (handled automatically by `agi_module/caller_lookup.py`).

---

## Setup Guide

### 1. Greeting Module (`greeting_module/`)
Pre-generated `.wav` files are already included in `greeting_module/greetings/`. To test locally or regenerate audio after editing `greeting_module/users.csv` (`phone,name`):

```bash
cd greeting_module
sudo apt install ffmpeg python3-venv
python3 -m venv venv
. venv/bin/activate
pip install -r requirements.txt

# Generate/verify all WAV files from users.csv + unknown.wav
python pregenerate.py

# Test lookup for a single number (prints full .wav path)
python greet.py 9876543210
```

---

### 2. IVR Asterisk & AGI Server (`ivr_asterisk/` + `agi_module/`)
Run on the IVR Asterisk machine (default trunk IP: `100.96.0.3`):

1. **Install the AGI script and greeting module into Asterisk's AGI directory:**
   ```bash
   sudo cp agi_module/caller_lookup.py /var/lib/asterisk/agi-bin/
   sudo cp -r greeting_module /var/lib/asterisk/agi-bin/greeting_module
   sudo chmod 755 /var/lib/asterisk/agi-bin/caller_lookup.py
   sudo chown -R asterisk:asterisk /var/lib/asterisk/agi-bin
   ```

2. **Install the Asterisk configuration files:**
   ```bash
   sudo cp ivr_asterisk/pjsip.conf /etc/asterisk/pjsip.conf
   sudo cp ivr_asterisk/extensions.conf /etc/asterisk/extensions.conf
   ```
   - Update `[1001-by-ip]` `match=` in `/etc/asterisk/pjsip.conf` if your Carrier Asterisk or SIPp IP addresses differ from `100.96.0.1,100.96.0.10,100.96.0.4`.
   - Replace `CHANGE_THIS_PASSWORD` in `[auth1001]` (and re-add `auth=auth1001` under `[1001]`) if enabling password auth for direct phone registration.

3. **Reload Asterisk and verify:**
   ```bash
   sudo asterisk -rx "module reload res_pjsip.so"
   sudo asterisk -rx "dialplan reload"
   sudo asterisk -rvvv
   ```
   On incoming calls, the console logs `AGI: found <name>` (or `AGI: unknown caller <number>`) and plays the matching greeting file before hanging up.

---

### 3. Carrier Asterisk (`carrier_asterisk/`)
Run on the Carrier Asterisk machine (default IP: `100.96.0.4`):

1. **Install the carrier configuration:**
   ```bash
   sudo cp carrier_asterisk/pjsip.conf /etc/asterisk/pjsip.conf
   sudo cp carrier_asterisk/extensions.conf /etc/asterisk/extensions.conf
   sudo systemctl restart asterisk
   ```
   - Update `external_signaling_address` / `external_media_address` if the Carrier IP is not `100.96.0.4`.
   - Update `[vikas]` (`contact=`) and `[vikas-ip]` (`match=`) if the IVR Asterisk IP is not `100.96.0.3`, and update `[robin-ip]` (`match=`) if the SIPp client IP is not `100.96.0.1`.
   - Uses `endpoint_identifier_order=username,ip,anonymous` so Linphone registrations match by phone number while SIPp traffic matches by IP.

---

### 4. Testing Calls (`caller-sim/` or Linphone)

#### Option A: SIPp (Ubuntu `sip-tester`)
Install SIPp and run from inside `caller-sim/` (target `<TARGET_IP>:5060` can be Carrier Asterisk `100.96.0.4` or IVR Asterisk `100.96.0.3`):

```bash
sudo apt install sip-tester
cd caller-sim
```

- **Run all 4 numbers sequentially (one call at a time, 4 s apart):**
  ```bash
  sipp -sf call_csv.xml -inf callers.csv -s 1001 -l 1 -r 1 -rp 4000 -m 4 -i <LOCAL_IP> <TARGET_IP>:5060
  ```
- **Run a single specific caller number:**
  ```bash
  sipp -sf call_9876543210.xml -s 1001 -m 1 -i <LOCAL_IP> <TARGET_IP>:5060
  ```
  *(Available per-caller files: `call_9876543210.xml`, `call_9123456780.xml`, `call_9000000001.xml`, `call_9111111111.xml`.)*
- **Run authenticated `1001` test (if `auth=auth1001` is enabled):**
  ```bash
  sipp -sf call_hello.xml -s 1001 -au 1001 -ap <PASSWORD> -m 1 -i <LOCAL_IP> <TARGET_IP>:5060
  ```
- **Run baseline local loopback test (against `sipp -sn uas`):**
  ```bash
  sipp -sf call_1001.xml -s 1001 -m 1 -i <LOCAL_IP> <TARGET_IP>:5060
  ```

#### Option B: Linphone (live audio test)
1. Stop `sipp` if it is using UDP port `5060`.
2. In Linphone, choose **Use a SIP account** and enter:
   - **Username:** `9876543210` *(or `9123456780`, `9000000001`, `9111111111`)*
   - **SIP Domain:** `100.96.0.4` *(Carrier Asterisk)*
   - **Transport:** `UDP`
   - **Password:** any value *(no password is enforced on the carrier test accounts)*
3. Ensure **`PCMU`** (`ulaw`) is enabled under **Preferences -> Audio -> Codecs**.
4. Dial `1001` to hear the personalized greeting played back from the IVR Asterisk.

---

## Moving to a Real Phone Number (Production)
- Replace `carrier_asterisk/` with a real SIP trunk + DID number from a telecom/VoIP provider.
- Host the IVR Asterisk on a public IP (with UDP `5060` and RTP `10000-20000` open), update `ivr_asterisk/pjsip.conf` to trust the provider's SIP trunk IPs, and match the DID in `ivr_asterisk/extensions.conf`.
- `greeting_module/lookup.py` already normalizes incoming caller IDs to their last 10 digits, so country-code prefixes (e.g., `+91`) match `users.csv` without code changes.
