"""Emetteur : publie des mesures de climat simulees (temperature, humidite, pression).

Usage : python emetteur.py <IP_DU_BROKER> [--port-mqtt PORT] [--binome NOM] [--periode SECONDES]
"""
import argparse
import json
import random
import sys
import threading
import time
from datetime import datetime, timezone

from config import ajouter_options_broker, connecter, creer_client, lire_options, prefixe

# mesure : (unite, valeur moyenne, amplitude de la variation simulee)
MESURES = {
    "temperature": ("°C", 21.0, 2.0),
    "humidite": ("%", 45.0, 10.0),
    "pression": ("hPa", 1013.0, 5.0),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ajouter_options_broker(parser)
    parser.add_argument("--periode", type=float, default=5, help="secondes entre deux envois (defaut : 5)")
    args = lire_options(parser)

    client = creer_client("emetteur")
    refus = []  # rempli par le fil reseau, lu par la boucle principale
    reponse = threading.Event()  # le broker a repondu (accepte ou refuse)

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            refus.append(str(reason_code))
        else:
            print(f"Connecte a {args.broker}:{args.port_mqtt}")
        reponse.set()

    client.on_connect = on_connect
    connecter(client, args)
    client.loop_start()
    try:
        # On attend la reponse du broker avant de publier : sinon les premieres mesures seraient
        # affichees comme envoyees alors que la connexion peut encore etre refusee.
        if not reponse.wait(timeout=10):
            sys.exit(f"Pas de reponse du broker {args.broker}:{args.port_mqtt} apres 10 s.")
        while True:
            if refus:
                sys.exit(f"Connexion refusee par le broker : {refus[0]}")
            horodatage = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            for mesure, (unite, moyenne, amplitude) in MESURES.items():
                valeur = round(moyenne + random.uniform(-amplitude, amplitude), 1)
                topic = f"{prefixe(args.binome)}/{mesure}"
                message = json.dumps({"valeur": valeur, "unite": unite, "horodatage": horodatage}, ensure_ascii=False)
                # retain : un afficheur qui demarre recoit tout de suite la derniere valeur
                client.publish(topic, message, qos=1, retain=True)
                print(f"{topic} {message}")
            time.sleep(args.periode)
    except KeyboardInterrupt:
        print("\nArret de l'emetteur.")
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
