\# Carrier Asterisk (Jio/Airtel simulator)



Asterisk #1. Receives calls from the customer simulator (SIPp, Robin) and forwards extension 1001 over a SIP trunk to the customer-care Asterisk (Vikas).



\- Carrier IP: 100.96.0.4

\- Customer (Robin): 100.96.0.1, trusted by IP, no password

\- Customer-care Asterisk (Vikas): 100.96.0.3:5060, ulaw

\- Files: pjsip.conf, extensions.conf (copy to /etc/asterisk/ and restart Asterisk)

