#!/usr/bin/env bash
set -euo pipefail

# One-shot setup for the IVR Asterisk + AGI + Greeting Module VM.
# Usage:
#   sudo ./scripts/setup_ivr.sh [--carrier-ip <IP>] [--caller-ip <IP>]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

CARRIER_IP=""
CALLER_IP=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --carrier-ip) CARRIER_IP="${2:-}"; shift 2 ;;
    --caller-ip)  CALLER_IP="${2:-}"; shift 2 ;;
    -h|--help)
      echo "Usage: sudo $0 [--carrier-ip <CARRIER_IP>] [--caller-ip <CALLER_IP>]"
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

LOCAL_IP="$(hostname -I | awk '{print $1}')"
echo "Detected this VM's IP: ${LOCAL_IP:-unknown}"

if [[ -z "${CARRIER_IP}" ]]; then
  read -r -p "Enter Carrier Asterisk VM IP: " CARRIER_IP
fi
if [[ -z "${CALLER_IP}" ]]; then
  read -r -p "Enter Caller VM IP (optional, press Enter to trust only Carrier IP): " CALLER_IP
fi

validate_ip() {
  [[ "$1" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]]
}

if ! validate_ip "${CARRIER_IP}"; then
  echo "Invalid Carrier IP: '${CARRIER_IP}'" >&2
  exit 1
fi

MATCH_IPS="${CARRIER_IP}"
if [[ -n "${CALLER_IP}" ]]; then
  if ! validate_ip "${CALLER_IP}"; then
    echo "Invalid Caller IP: '${CALLER_IP}'" >&2
    exit 1
  fi
  MATCH_IPS="${CARRIER_IP},${CALLER_IP}"
fi

echo "[1/5] Installing Asterisk, Python, and ffmpeg..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y asterisk python3 python3-venv ffmpeg

echo "[2/5] Deploying AGI script and greeting_module to /var/lib/asterisk/agi-bin/..."
mkdir -p /var/lib/asterisk/agi-bin
cp "${REPO_ROOT}/agi_module/caller_lookup.py" /var/lib/asterisk/agi-bin/caller_lookup.py
rm -rf /var/lib/asterisk/agi-bin/greeting_module
cp -r "${REPO_ROOT}/greeting_module" /var/lib/asterisk/agi-bin/greeting_module
chmod 755 /var/lib/asterisk/agi-bin/caller_lookup.py
chown -R asterisk:asterisk /var/lib/asterisk/agi-bin

echo "[3/5] Writing /etc/asterisk/pjsip.conf and extensions.conf..."
[[ -f /etc/asterisk/pjsip.conf && ! -f /etc/asterisk/pjsip.conf.orig ]] && cp /etc/asterisk/pjsip.conf /etc/asterisk/pjsip.conf.orig
[[ -f /etc/asterisk/extensions.conf && ! -f /etc/asterisk/extensions.conf.orig ]] && cp /etc/asterisk/extensions.conf /etc/asterisk/extensions.conf.orig

sed "s|<CARRIER_IP>,<CALLER_IP>|${MATCH_IPS}|g" \
  "${REPO_ROOT}/ivr_asterisk/pjsip.conf" > /etc/asterisk/pjsip.conf
cp "${REPO_ROOT}/ivr_asterisk/extensions.conf" /etc/asterisk/extensions.conf
chown asterisk:asterisk /etc/asterisk/pjsip.conf /etc/asterisk/extensions.conf

echo "[4/5] Checking firewall (ufw)..."
if command -v ufw >/dev/null 2>&1 && ufw status | grep -q "Status: active"; then
  ufw allow 5060/udp
  ufw allow 10000:20000/udp
fi

echo "[5/5] Restarting Asterisk and verifying..."
systemctl enable asterisk >/dev/null 2>&1 || true
systemctl restart asterisk
sleep 2
asterisk -rx "pjsip show endpoints"
asterisk -rx "dialplan show internal"

echo ""
echo "IVR Asterisk ready at ${LOCAL_IP}:5060 (trusting ${MATCH_IPS})."
echo "Run 'sudo asterisk -rvvv' to watch live calls."
