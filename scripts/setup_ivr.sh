#!/usr/bin/env bash
set -euo pipefail

# One-shot setup for the IVR Asterisk + AGI + Greeting + Vosk STT + Response VM.
# Usage:
#   sudo ./scripts/setup_ivr.sh [--carrier-ip <IP>] [--caller-ip <IP>]

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

VOSK_MODEL_URL="https://alphacephei.com/vosk/models/vosk-model-small-en-in-0.4.zip"
VOSK_MODEL_DIR_NAME="vosk-model-small-en-in-0.4"
AGI_BIN="/var/lib/asterisk/agi-bin"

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

echo "[1/6] Installing Asterisk, Python, ffmpeg, curl, and unzip..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y asterisk python3 python3-venv ffmpeg curl unzip

echo "[2/6] Setting up Python venv with Vosk STT in ${AGI_BIN}/venv..."
mkdir -p "${AGI_BIN}"
if [[ ! -x "${AGI_BIN}/venv/bin/python3" ]]; then
  python3 -m venv "${AGI_BIN}/venv"
fi
"${AGI_BIN}/venv/bin/pip" install --no-cache-dir -q --upgrade pip vosk gTTS

echo "[3/6] Installing Vosk Indian-English model (${VOSK_MODEL_DIR_NAME})..."
if [[ ! -d "${AGI_BIN}/vosk-model/am" ]]; then
  TMP_DIR="$(mktemp -d)"
  trap 'rm -rf "${TMP_DIR}"' EXIT
  curl -fsSL "${VOSK_MODEL_URL}" -o "${TMP_DIR}/vosk.zip"
  unzip -q "${TMP_DIR}/vosk.zip" -d "${TMP_DIR}"
  rm -rf "${AGI_BIN}/vosk-model"
  mv "${TMP_DIR}/${VOSK_MODEL_DIR_NAME}" "${AGI_BIN}/vosk-model"
fi

echo "[4/6] Deploying AGI scripts, speech_to_text.py, greeting_module, and response_module..."
cp "${REPO_ROOT}/agi_module/caller_lookup.py" "${AGI_BIN}/caller_lookup.py"
cp "${REPO_ROOT}/agi_module/ivr_conversation.py" "${AGI_BIN}/ivr_conversation.py"
cp "${REPO_ROOT}/ivr_asterisk/speech_to_text.py" "${AGI_BIN}/speech_to_text.py"
mkdir -p "${AGI_BIN}/greeting_module/greetings" "${AGI_BIN}/response_module"
cp "${REPO_ROOT}/greeting_module/"*.py "${REPO_ROOT}/greeting_module/requirements.txt" "${AGI_BIN}/greeting_module/"
[[ -f "${AGI_BIN}/greeting_module/users.csv" ]] || cp "${REPO_ROOT}/greeting_module/users.csv" "${AGI_BIN}/greeting_module/users.csv"
for wav in "${REPO_ROOT}/greeting_module/greetings/"*.wav; do
  base="$(basename "${wav}")"
  [[ -f "${AGI_BIN}/greeting_module/greetings/${base}" ]] || cp "${wav}" "${AGI_BIN}/greeting_module/greetings/${base}"
done
cp -r "${REPO_ROOT}/response_module/"* "${AGI_BIN}/response_module/"
rm -f "${AGI_BIN}/response_module/stt.py"
chmod 755 "${AGI_BIN}/caller_lookup.py" "${AGI_BIN}/ivr_conversation.py" "${AGI_BIN}/speech_to_text.py"
chown -R asterisk:asterisk "${AGI_BIN}"

echo "[5/6] Writing /etc/asterisk/pjsip.conf and extensions.conf..."
[[ -f /etc/asterisk/pjsip.conf && ! -f /etc/asterisk/pjsip.conf.orig ]] && cp /etc/asterisk/pjsip.conf /etc/asterisk/pjsip.conf.orig
[[ -f /etc/asterisk/extensions.conf && ! -f /etc/asterisk/extensions.conf.orig ]] && cp /etc/asterisk/extensions.conf /etc/asterisk/extensions.conf.orig

sed "s|<CARRIER_IP>,<CALLER_IP>|${MATCH_IPS}|g" \
  "${REPO_ROOT}/ivr_asterisk/pjsip.conf" > /etc/asterisk/pjsip.conf
cp "${REPO_ROOT}/ivr_asterisk/extensions.conf" /etc/asterisk/extensions.conf
chown asterisk:asterisk /etc/asterisk/pjsip.conf /etc/asterisk/extensions.conf

echo "[6/6] Checking firewall (ufw), restarting Asterisk, and verifying..."
if command -v ufw >/dev/null 2>&1 && ufw status | grep -q "Status: active"; then
  ufw allow 5060/udp
  ufw allow 10000:20000/udp
fi

systemctl enable asterisk >/dev/null 2>&1 || true
systemctl restart asterisk
sleep 2
asterisk -rx "pjsip show endpoints"
asterisk -rx "dialplan show internal"

echo ""
echo "IVR Asterisk ready at ${LOCAL_IP}:5060 (trusting ${MATCH_IPS})."
echo "Run 'sudo asterisk -rvvv' to watch live calls."
