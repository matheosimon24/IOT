"""Lecture du .env et creation du client MQTT, commun a l'emetteur et a l'afficheur."""
import re
import socket
import sys
from pathlib import Path

import paho.mqtt.client as mqtt

PORT = 1883


def lire_env():
    chemin = Path(__file__).with_name(".env")
    if not chemin.exists():
        sys.exit(f"Fichier .env introuvable ({chemin}) : demandez-le a votre binome.")
    lignes = chemin.read_text(encoding="utf-8-sig").splitlines()
    return dict(ligne.strip().split("=", 1) for ligne in lignes if "=" in ligne)


def creer_client(role, nom=None):
    """Client authentifie avec le compte `role` (emetteur ou afficheur) du .env."""
    env = lire_env()
    # Identifiant client en ASCII uniquement (voir le piege note dans le README)
    poste = re.sub(r"[^A-Za-z0-9_-]", "", socket.gethostname())
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"{nom or role}-{poste}")
    client.username_pw_set(env[f"MQTT_USER_{role.upper()}"], env[f"MQTT_PASS_{role.upper()}"])
    return client
