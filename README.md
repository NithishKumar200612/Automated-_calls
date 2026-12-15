# Automated-_calls

# SIPp caller simulation (component 1)

Simulates incoming SIP calls to customer care extension `1001` (`PCMU/8000` over UDP port `5060`), with no real phone numbers and no external calls.

## Files (`caller-sim/`)
- `call_1001.xml`: baseline unauthenticated single-call scenario (`From: 9876543210`, 4 s hold, SIPp sends `BYE`)
- `call_hello.xml`: authenticated single-call scenario (`From: 1001`, handles `401` digest auth, waits for Asterisk `BYE`)
- `call_csv.xml`: sequential CSV-driven scenario using `[field0]` in `From` / `Contact`, waits for Asterisk `BYE`
- `callers.csv`: sequential caller IDs (`9876543210`, `9123456780`, `9000000001`, `9111111111`)
- `call_9876543210.xml`, `call_9123456780.xml`, `call_9000000001.xml`, `call_9111111111.xml`: per-caller scenarios to trigger each number individually
- `call_1001_*_screen.log`, `call_1001_*_messages.log`: local SIPp loopback test logs

## Requirements
- Ubuntu with SIPp 3.7.7 (apt package name: `sip-tester`)
- Network access to the target Asterisk server (team network)

## How to run
Run from inside `caller-sim/`, replacing the IPs with your private team-network address and the target Asterisk address:

1. **All 4 numbers one-by-one via CSV:**
   ```bash
   sipp -sf call_csv.xml -inf callers.csv -s 1001 -l 1 -r 1 -rp 4000 -m 4 -i <my 100.x IP> <target 100.x IP>:5060
   ```
   - `-inf callers.csv`: injects each caller number sequentially into `[field0]`
   - `-l 1 -r 1 -rp 4000 -m 4`: places 1 call at a time, 4 s apart, stopping after 4 calls

2. **One specific caller number at a time (e.g., `9876543210`):**
   ```bash
   sipp -sf call_9876543210.xml -s 1001 -m 1 -i <my 100.x IP> <target 100.x IP>:5060
   ```
   *(Swap `call_9876543210.xml` for `call_9123456780.xml`, `call_9000000001.xml`, or `call_9111111111.xml`.)*

3. **Authenticated `1001` test (`call_hello.xml`):**
   ```bash
   sipp -sf call_hello.xml -s 1001 -au 1001 -ap <password> -m 1 -i <my 100.x IP> <target 100.x IP>:5060
   ```

4. **Baseline single-call loopback (`call_1001.xml`):**
   ```bash
   sipp -sf call_1001.xml -s 1001 -m 1 -i <my 100.x IP> <target 100.x IP>:5060
   ```

## Test results
- Local test against SIPp's own server (`sipp -sn uas`): 1 successful call, 0 failed, 4 s hold confirmed (`call_1001_18271_screen.log`, `call_1001_5275_screen.log`).
- Asterisk integration test (extension `1001`): `call_hello.xml` succeeded; all 4 caller numbers connected to Asterisk and ended cleanly after greeting playback.
