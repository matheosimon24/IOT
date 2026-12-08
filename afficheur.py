"""Afficheur : affiche les mesures de climat de son binome publiees sur le broker.

Usage : python afficheur.py <IP_DU_BROKER> [--port-mqtt PORT] [--binome NOM] [--tous]
"""
import argparse
import json
import sys
from datetime import datetime

from config import ajouter_options_broker, connecter, creer_client, lire_options, prefixe

NOMS = {"temperature": "Température", "humidite": "Humidité", "pression": "Pression"}


def heure_locale(horodatage):
    """'2026-12-08T14:34:18Z' (UTC) -> '15:34:18' (heure locale du poste)."""
    try:
        return datetime.fromisoformat(horodatage.replace("Z", "+00:00")).astimezone().strftime("%H:%M:%S")
    except (AttributeError, ValueError):
        return "?"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ajouter_options_broker(parser)
    parser.add_argument("--tous", action="store_true", help="ecouter tous les binomes (salle/+/climat/#)")
    args = lire_options(parser)
    topic = "salle/+/climat/#" if args.tous else f"{prefixe(args.binome)}/#"

    client = creer_client("afficheur")
    refus = []

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            refus.append(str(reason_code))
            client.disconnect()  # fait sortir loop_forever
            return
        print(f"Connecte a {args.broker}:{args.port_mqtt}, ecoute de {topic} - Ctrl+C pour arreter")
        # Abonnement ici pour qu'il soit refait apres une reconnexion
        client.subscribe(topic, qos=1)

    def on_disconnect(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            print(f"Deconnecte du broker ({reason_code}), nouvelle tentative...", file=sys.stderr)

    def on_message(client, userdata, msg):
        reception = datetime.now().strftime("%H:%M:%S")
        parties = msg.topic.split("/")  # salle/<binome>/climat/<mesure>
        nom = NOMS.get(parties[-1], parties[-1])
        if args.tous and len(parties) > 1:
            nom = f"{parties[1]} / {nom}"
        texte = msg.payload.decode("utf-8", errors="replace")
        try:
            m = json.loads(texte)
            ligne = f"{reception}  {nom:<12} {m['valeur']:>7} {m['unite']}"
            if msg.retain:
                ligne += f"   (derniere valeur connue, mesuree a {heure_locale(m['horodatage'])})"
        except (ValueError, KeyError, TypeError):
            # Message qui ne suit pas le format convenu : affiche tel quel
            ligne = f"{reception}  {msg.topic} : {texte}"
        print(ligne)

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_message = on_message
    connecter(client, args)
    try:
        client.loop_forever()
    except KeyboardInterrupt:
        print("\nArret de l'afficheur.")
        client.disconnect()
    if refus:
        sys.exit(f"Connexion refusee par le broker : {refus[0]}")


if __name__ == "__main__":
    main()
