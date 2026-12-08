#!/usr/bin/env bash
# Publie un message avec le compte "debug" (equivalent Linux de mqtt-pub.ps1).
# Usage : ./tools/mqtt-pub.sh <IP_DU_BROKER> [message] [topic] [-r]   (-r en dernier = message retenu)
set -euo pipefail
. "$(dirname "$0")/_mqtt-common.sh"
HOST="${1:?Usage : $0 <IP_DU_BROKER> [message] [topic] [-r]}"
ID="debug-pub-$(ascii_id "$(hostname)")"
MSG="${2:-ping depuis $ID}"
TOPIC="${3:-salle/test/climat/ping}"
EXTRA=()
[ "${4:-}" = "-r" ] && EXTRA+=(-r)
mosq mosquitto_pub -h "$HOST" -p 1883 -i "$ID" -u "$(env_get MQTT_USER_DEBUG)" -P "$(env_get MQTT_PASS_DEBUG)" -t "$TOPIC" -m "$MSG" "${EXTRA[@]}"
echo "Publie sur $TOPIC : $MSG"
