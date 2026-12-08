"""Configuration commune a l'emetteur, a l'afficheur et a l'interface.

Chaque reglage se change sans toucher au code, par ordre de priorite :
  1. argument de la ligne de commande   (ex. --port-mqtt 1884)
  2. variable d'environnement           (ex. MQTT_PORT=1884)
  3. ligne dans le fichier .env          (ex. MQTT_PORT=1884)
  4. valeur par defaut                   (port 1883, binome "demo")
"""
import argparse
import os
import re
import socket
import sys
from pathlib import Path

import paho.mqtt.client as mqtt

FICHIER_ENV = Path(__file__).with_name(".env")


def lire_env():
    if not FICHIER_ENV.exists():
        sys.exit(f"Fichier .env introuvable ({FICHIER_ENV}) : demandez-le a votre binome.")
    lignes = FICHIER_ENV.read_text(encoding="utf-8-sig").splitlines()
    return dict(
        ligne.strip().split("=", 1)
        for ligne in lignes
        if "=" in ligne and not ligne.lstrip().startswith("#")
    )


def reglage(nom, defaut=None):
    """Valeur d'un reglage : variable d'environnement, sinon .env, sinon defaut."""
    return os.environ.get(nom) or lire_env().get(nom) or defaut


def ajouter_options_broker(parser, avec_binome=True):
    """Ajoute l'adresse du broker, son port et (option) le nom du binome au parser."""
    parser.add_argument(
        "broker", nargs="?", default=reglage("MQTT_BROKER"),
        help="adresse IP du broker (ou variable MQTT_BROKER)",
    )
    parser.add_argument(
        "--port-mqtt", type=int, default=int(reglage("MQTT_PORT", "1883")),
        help="port du broker (ou variable MQTT_PORT ; defaut : 1883)",
    )
    if avec_binome:
        parser.add_argument(
            "--binome", default=reglage("MQTT_BINOME", "demo"),
            help="nom du binome dans les topics salle/<binome>/climat/ (ou variable MQTT_BINOME ; defaut : demo)",
        )


def lire_options(parser):
    args = parser.parse_args()
    if not args.broker:
        parser.error("adresse du broker manquante : la passer en argument ou dans MQTT_BROKER")
    return args


def prefixe(binome):
    return f"salle/{binome}/climat"


def creer_client(role, nom=None):
    """Client authentifie avec le compte `role` (emetteur ou afficheur) du .env."""
    env = lire_env()
    cle_user, cle_pass = f"MQTT_USER_{role.upper()}", f"MQTT_PASS_{role.upper()}"
    if cle_user not in env or cle_pass not in env:
        sys.exit(f"Identifiants {cle_user} / {cle_pass} absents du fichier .env.")
    # Identifiant client en ASCII uniquement (voir le piege note dans le README)
    poste = re.sub(r"[^A-Za-z0-9_-]", "", socket.gethostname())
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"{nom or role}-{poste}")
    client.username_pw_set(env[cle_user], env[cle_pass])
    return client


def connecter(client, args):
    """Connexion au broker, avec un message clair au lieu d'une trace si elle echoue."""
    try:
        client.connect(args.broker, args.port_mqtt)
    except OSError as erreur:
        sys.exit(f"Broker injoignable ({args.broker}:{args.port_mqtt}) : {erreur}")
