# AGI module (person C)

Asterisk hands each call to caller_lookup.py. It reads the caller ID, looks the user up with Santhosh's greeting_module, and plays that person's greeting (or the unknown greeting).

## Setup on the Asterisk server
1. Copy the files:
   sudo cp agi_module/caller_lookup.py /var/lib/asterisk/agi-bin/
   sudo cp -r greeting_module /var/lib/asterisk/agi-bin/greeting_module
2. Permissions:
   sudo chmod 755 /var/lib/asterisk/agi-bin/caller_lookup.py
   sudo chown -R asterisk:asterisk /var/lib/asterisk/agi-bin
3. Add the sections from pjsip_test.conf to /etc/asterisk/pjsip.conf and the sections from extensions_snippet.conf to /etc/asterisk/extensions.conf
4. Reload:
   sudo asterisk -rx "module reload res_pjsip.so"
   sudo asterisk -rx "dialplan reload"

## Test
1. Open the console: sudo asterisk -rvvv
2. Run the SIPp scenario against the server. In the console you should see:
   AGI: found <name>
   Playing '.../greetings/<number>.slin'
   Unknown numbers show "AGI: unknown caller <number>" and play unknown.slin.
