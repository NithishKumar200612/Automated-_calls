\# Carrier Asterisk (Jio/Airtel simulator)



Asterisk #1. Receives calls from customers (SIPp or Linphone) and forwards extension 1001 over a SIP trunk to the customer-care Asterisk (Vikas).



\- Carrier IP: 100.96.0.4

\- Customer (Robin): 100.96.0.1

\- Customer-care Asterisk (Vikas): 100.96.0.3:5060, ulaw

\- Customer accounts: 9876543210, 9123456780, 9000000001, 9111111111 (no passwords, any password works in Linphone)

\- endpoint\_identifier\_order=username,ip,anonymous, so Linphone registrations are matched by username first

\- Linphone setup: username = the number, domain = 100.96.0.4, transport UDP, PCMU codec

\- Files: pjsip.conf, extensions.conf (copy to /etc/asterisk/ and restart Asterisk)

