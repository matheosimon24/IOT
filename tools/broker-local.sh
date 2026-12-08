#!/usr/bin/env bash
# Lance le broker de l'exercice sur ce poste (Linux, via Docker), avec les memes comptes (.env) et la meme ACL.
# Utile pour tester sans le poste Windows, ou pour heberger le broker ici.
# Usage : ./tools/broker-local.sh        (Ctrl+C pour arreter)
set -euo pipefail
. "$(dirname "$0")/_mqtt-common.sh"
TMP="$(mktemp -d)"; trap 'docker run --rm -v "$TMP:/c" "$IMAGE" sh -c "rm -f /c/*" >/dev/null 2>&1; rm -rf "$TMP"' EXIT
cp "$ROOT/broker/acl" "$TMP/acl"
cp "$ROOT/broker/mosquitto.docker.conf" "$TMP/mosquitto.conf"
: > "$TMP/passwd"
chmod 755 "$TMP"; chmod 644 "$TMP"/*
# Fichier de mots de passe haches regenere a partir du .env (mots de passe passes par l'environnement, pas en argument)
U1="$(env_get MQTT_USER_EMETTEUR)" P1="$(env_get MQTT_PASS_EMETTEUR)" \
U2="$(env_get MQTT_USER_AFFICHEUR)" P2="$(env_get MQTT_PASS_AFFICHEUR)" \
U3="$(env_get MQTT_USER_DEBUG)" P3="$(env_get MQTT_PASS_DEBUG)" \
docker run --rm -e U1 -e P1 -e U2 -e P2 -e U3 -e P3 -v "$TMP:/mosquitto/config" "$IMAGE" sh -c '
    cd /mosquitto/config &&
    mosquitto_passwd -b passwd "$U1" "$P1" && mosquitto_passwd -b passwd "$U2" "$P2" && mosquitto_passwd -b passwd "$U3" "$P3" &&
    chown mosquitto passwd acl && chmod 600 passwd acl' >/dev/null 2>&1 || { echo "Generation du fichier passwd impossible." >&2; exit 1; }
echo "Broker sur le port 1883 - adresses de ce poste : $(hostname -I)" >&2
docker run --rm --name iot-mosquitto -p 1883:1883 -v "$TMP:/mosquitto/config" "$IMAGE" \
    mosquitto -c /mosquitto/config/mosquitto.conf -v
