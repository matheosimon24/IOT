"""Afficheur : affiche les mesures de climat publiees sur le broker.

Usage : python afficheur.py <IP_DU_BROKER> [--topic "salle/+/climat/#"]
"""
import argparse
import json
import sys

from config import PORT, creer_client


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("broker", help="adresse IP du broker")
    parser.add_argument("--topic", default="salle/+/climat/#", help="topic a ecouter (defaut : tous les binomes)")
    args = parser.parse_args()

    client = creer_client("afficheur")

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            sys.exit(f"Connexion refusee par le broker : {reason_code}")
        print(f"Connecte a {args.broker}:{PORT}, ecoute de {args.topic} - Ctrl+C pour arreter")
        # Abonnement ici pour qu'il soit refait apres une reconnexion
        client.subscribe(args.topic, qos=1)

    def on_message(client, userdata, msg):
        texte = msg.payload.decode("utf-8", errors="replace")
        origine = " (retenu)" if msg.retain else ""
        try:
            m = json.loads(texte)
            print(f"[{m['horodatage']}] {msg.topic} : {m['valeur']} {m['unite']}{origine}")
        except (ValueError, KeyError, TypeError):
            # Message qui ne suit pas le format convenu : affiche tel quel
            print(f"{msg.topic} : {texte}{origine}")

    client.on_connect = on_connect
    client.on_message = on_message
    try:
        client.connect(args.broker, PORT)
    except OSError as erreur:
        sys.exit(f"Broker injoignable ({args.broker}:{PORT}) : {erreur}")
    try:
        client.loop_forever()
    except KeyboardInterrupt:
        client.disconnect()


if __name__ == "__main__":
    main()
