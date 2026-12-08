"""Emetteur : publie des mesures de climat simulees (temperature, humidite, pression).

Usage : python emetteur.py <IP_DU_BROKER> [--binome NOM] [--periode SECONDES]
"""
import argparse
import json
import random
import sys
import time
from datetime import datetime, timezone

from config import PORT, creer_client

# mesure : (unite, valeur moyenne, amplitude de la variation simulee)
MESURES = {
    "temperature": ("°C", 21.0, 2.0),
    "humidite": ("%", 45.0, 10.0),
    "pression": ("hPa", 1013.0, 5.0),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("broker", help="adresse IP du broker")
    parser.add_argument("--binome", default="demo", help="nom du binome dans le topic (defaut : demo)")
    parser.add_argument("--periode", type=float, default=5, help="secondes entre deux envois (defaut : 5)")
    args = parser.parse_args()

    client = creer_client("emetteur")
    refus = []  # rempli par le fil reseau, lu par la boucle principale

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            refus.append(str(reason_code))
        else:
            print(f"Connecte a {args.broker}:{PORT}")

    client.on_connect = on_connect
    try:
        client.connect(args.broker, PORT)
    except OSError as erreur:
        sys.exit(f"Broker injoignable ({args.broker}:{PORT}) : {erreur}")
    client.loop_start()
    try:
        while True:
            if refus:
                sys.exit(f"Connexion refusee par le broker : {refus[0]}")
            horodatage = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            for mesure, (unite, moyenne, amplitude) in MESURES.items():
                valeur = round(moyenne + random.uniform(-amplitude, amplitude), 1)
                topic = f"salle/{args.binome}/climat/{mesure}"
                message = json.dumps({"valeur": valeur, "unite": unite, "horodatage": horodatage}, ensure_ascii=False)
                # retain : un afficheur qui demarre recoit tout de suite la derniere valeur
                client.publish(topic, message, qos=1, retain=True)
                print(f"{topic} {message}")
            time.sleep(args.periode)
    except KeyboardInterrupt:
        pass
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
