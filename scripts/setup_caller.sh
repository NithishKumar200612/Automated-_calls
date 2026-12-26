#!/usr/bin/env bash
set -euo pipefail

# Helper setup for the Caller VM (installs SIPp + AppImage FUSE support and prints run commands).
# Usage:
#   sudo ./scripts/setup_caller.sh [--carrier-ip <IP>]

CARRIER_IP=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --carrier-ip) CARRIER_IP="${2:-}"; shift 2 ;;
    -h|--help)
      echo "Usage: sudo $0 [--carrier-ip <CARRIER_IP>]"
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

CALLER_IP="$(hostname -I | awk '{print $1}')"
if [[ -z "${CARRIER_IP}" ]]; then
  read -r -p "Enter Carrier Asterisk VM IP (for example command output): " CARRIER_IP
fi

echo "[1/2] Installing sip-tester (SIPp) and FUSE library for Linphone AppImage..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y sip-tester
apt-get install -y libfuse2 || apt-get install -y libfuse2t64 || true

echo "[2/2] Caller VM prerequisites installed."
echo ""
echo "Detected Caller VM IP: ${CALLER_IP}"
echo ""
echo "=== Linphone (GUI Softphone) ==="
echo "1. Download the Linux AppImage from https://www.linphone.org/technical-corner/linphone"
echo "2. Make it executable and launch:"
echo "     chmod +x Linphone-*.AppImage && ./Linphone-*.AppImage"
echo "3. Choose 'Use a SIP account':"
echo "     Username : 9876543210  (or 9123456780, 9000000001, 9111111111)"
echo "     Domain   : ${CARRIER_IP:-<CARRIER_IP>}"
echo "     Transport: UDP"
echo "     Password : any text (e.g. 1234)"
echo "4. Enable PCMU under Preferences -> Audio -> Codecs, then dial 1001."
echo ""
echo "=== SIPp (Automated Caller Simulation) ==="
echo "Make sure Linphone is closed first (port 5060 conflict), then run from caller-sim/:"
echo "  sipp -sf call_csv.xml -inf callers.csv -s 1001 -l 1 -r 1 -rp 4000 -m 4 -i ${CALLER_IP} ${CARRIER_IP:-<CARRIER_IP>}:5060"
