#!/usr/bin/env bash
# Abonne le compte "debug" a un topic et affiche les messages recus (equivalent Linux de mqtt-sub.ps1).
# Usage : ./tools/mqtt-sub.sh <IP_DU_BROKER> [topic] [port]        (topic par defaut : salle/#)
set -euo pipefail
. "$(dirname "$0")/_mqtt-common.sh"
HOST="${1:?Usage : $0 <IP_DU_BROKER> [topic] [port]}"
TOPIC="${2:-salle/#}"
PORT="${3:-1883}"
ID="debug-sub-$(ascii_id "$(hostname)")"
echo "Abonnement a '$TOPIC' sur $HOST:$PORT (client $ID) - Ctrl+C pour arreter" >&2
mosq mosquitto_sub -h "$HOST" -p "$PORT" -i "$ID" -u "$(env_get MQTT_USER_DEBUG)" -P "$(env_get MQTT_PASS_DEBUG)" -t "$TOPIC" -v
