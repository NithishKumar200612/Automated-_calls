#!/usr/bin/env python3
import os
import sys

MODULE_DIR = "/var/lib/asterisk/agi-bin/greeting_module"
sys.path.insert(0, MODULE_DIR)
from lookup import get_user, normalize

GREETINGS = os.path.join(MODULE_DIR, "greetings")

def agi_command(cmd):
    sys.stdout.write(cmd + "\n")
    sys.stdout.flush()
    return sys.stdin.readline().strip()

env = {}
while True:
    line = sys.stdin.readline().strip()
    if line == "":
        break
    if ":" in line:
        key, value = line.split(":", 1)
        env[key.strip()] = value.strip()

caller_id = env.get("agi_callerid", "unknown")
user = get_user(caller_id)

audio = os.path.join(GREETINGS, "unknown")
if user:
    candidate = os.path.join(GREETINGS, normalize(user["phone"]))
    if os.path.exists(candidate + ".wav"):
        audio = candidate
    agi_command('VERBOSE "AGI: found %s" 1' % user["name"])
    agi_command('SET VARIABLE CALLER_NAME "%s"' % user["name"])
else:
    agi_command('VERBOSE "AGI: unknown caller %s" 1' % caller_id)

agi_command('EXEC Playback %s' % audio)
