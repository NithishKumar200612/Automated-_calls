#!/usr/bin/env bash
set -euo pipefail

# One-shot setup for the Carrier Asterisk VM (simulates telecom provider).
# Usage:
#   sudo ./scripts/setup_carrier.sh [--carrier-ip <IP>] [--ivr-ip <IP>] [--caller-ip <IP>]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

CARRIER_IP=""
IVR_IP=""
CALLER_IP=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --carrier-ip) CARRIER_IP="${2:-}"; shift 2 ;;
    --ivr-ip)     IVR_IP="${2:-}"; shift 2 ;;
    --caller-ip)  CALLER_IP="${2:-}"; shift 2 ;;
    -h|--help)
      echo "Usage: sudo $0 [--carrier-ip <CARRIER_IP>] [--ivr-ip <IVR_IP>] [--caller-ip <CALLER_IP>]"
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Please run as root: sudo $0 $*" >&2
  exit 1
fi

DETECTED_IP="$(hostname -I | awk '{print $1}')"
if [[ -z "${CARRIER_IP}" ]]; then
  read -r -p "Enter this Carrier VM's IP [${DETECTED_IP}]: " CARRIER_IP
  CARRIER_IP="${CARRIER_IP:-${DETECTED_IP}}"
fi
if [[ -z "${IVR_IP}" ]]; then
  read -r -p "Enter IVR Asterisk VM IP: " IVR_IP
fi
if [[ -z "${CALLER_IP}" ]]; then
  read -r -p "Enter Caller VM IP (for SIPp / IP-based calls): " CALLER_IP
fi

validate_ip() {
  [[ "$1" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]]
}

for label_ip in "Carrier:${CARRIER_IP}" "IVR:${IVR_IP}" "Caller:${CALLER_IP}"; do
  name="${label_ip%%:*}"
  val="${label_ip#*:}"
  if ! validate_ip "${val}"; then
    echo "Invalid ${name} IP: '${val}'" >&2
    exit 1
  fi
done

echo "[1/4] Installing Asterisk..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y asterisk

echo "[2/4] Writing /etc/asterisk/pjsip.conf and extensions.conf..."
[[ -f /etc/asterisk/pjsip.conf && ! -f /etc/asterisk/pjsip.conf.orig ]] && cp /etc/asterisk/pjsip.conf /etc/asterisk/pjsip.conf.orig
[[ -f /etc/asterisk/extensions.conf && ! -f /etc/asterisk/extensions.conf.orig ]] && cp /etc/asterisk/extensions.conf /etc/asterisk/extensions.conf.orig

sed -e "s|<CARRIER_IP>|${CARRIER_IP}|g" \
    -e "s|<IVR_IP>|${IVR_IP}|g" \
    -e "s|<CALLER_IP>|${CALLER_IP}|g" \
    "${REPO_ROOT}/carrier_asterisk/pjsip.conf" > /etc/asterisk/pjsip.conf
cp "${REPO_ROOT}/carrier_asterisk/extensions.conf" /etc/asterisk/extensions.conf
chown asterisk:asterisk /etc/asterisk/pjsip.conf /etc/asterisk/extensions.conf

echo "[3/4] Checking firewall (ufw)..."
if command -v ufw >/dev/null 2>&1 && ufw status | grep -q "Status: active"; then
  ufw allow 5060/udp
  ufw allow 10000:20000/udp
fi

echo "[4/4] Restarting Asterisk and verifying..."
systemctl enable asterisk >/dev/null 2>&1 || true
systemctl restart asterisk
sleep 2
asterisk -rx "pjsip show endpoints"
asterisk -rx "dialplan show from-customers"

echo ""
echo "Carrier Asterisk ready at ${CARRIER_IP}:5060 -> forwarding 1001 to ${IVR_IP}:5060."
echo "Run 'sudo asterisk -rvvv' to watch live calls."
