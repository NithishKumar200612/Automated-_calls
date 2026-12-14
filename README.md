# Automated-_calls

# SIPp caller simulation (component 1)

Simulates an incoming SIP call to a customer care extension, with no real
phone numbers and no external calls.

## Files
- `call_1001.xml`: SIPp scenario
- `call_1001_*_screen.log`: output of the local test run

## What the scenario does
INVITE to the target extension, waits for 180 Ringing and 200 OK, sends ACK,
holds the call for 4 seconds, then sends BYE and waits for 200 OK.
The caller number in the SIP headers is 9876543210.
The scenario sends no audio yet. Voice playback is a later step.

## Requirements
- Ubuntu with SIPp 3.7.7 (apt package name: `sip-tester`)
- Network access to the target Asterisk server (team network)

## How to run
Replace the IPs with your private team-network address and the target's address:

    sipp -sf call_1001.xml -s 1001 -m 1 -i <my 100.x IP> <target 100.x IP>:5060

- `-s 1001` is the extension that is dialled
- `-m 1` places one call and stops

## Test results
- Local test against SIPp's own server (sipp -sn uas): 1 successful call,
  0 failed, 4 s hold confirmed.
- Test against Asterisk (extension 1001): not run yet.
  Result: <fill in after testing>
