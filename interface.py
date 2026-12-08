"""Interface web : affiche dans le navigateur les dernieres mesures recues du broker.

Usage : python interface.py <IP_DU_BROKER> [--port 8000]     puis ouvrir http://localhost:8000
"""
import argparse
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from config import PORT, creer_client

mesures = {}  # topic -> {"valeur", "unite", "horodatage"}
verrou = threading.Lock()

PAGE = """<!DOCTYPE html>
<html lang="fr"><head><meta charset="utf-8"><title>Climat des salles</title>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
  body { font-family: system-ui, sans-serif; margin: 2rem; background: #f4f5f7; color: #1c1f26; }
  h1 { font-size: 1.4rem; } h2 { font-size: 1rem; margin: 1.5rem 0 .5rem; color: #555; }
  .cartes { display: flex; flex-wrap: wrap; gap: 1rem; }
  .carte { background: #fff; border-radius: 10px; padding: 1rem 1.25rem; min-width: 170px; box-shadow: 0 1px 3px #0002; }
  .nom { text-transform: capitalize; color: #666; font-size: .9rem; }
  .valeur { font-size: 2rem; font-weight: 600; margin: .2rem 0; }
  .heure { color: #888; font-size: .8rem; }
  #etat { color: #888; font-size: .85rem; }
  @media (prefers-color-scheme: dark) { body { background: #16181d; color: #e8eaee; } .carte { background: #22252c; } }
</style></head><body>
<h1>Climat des salles</h1><div id="etat">Connexion...</div><div id="contenu"></div>
<script>
function el(tag, classe, texte) { const e = document.createElement(tag); if (classe) e.className = classe; if (texte !== undefined) e.textContent = texte; return e; }
async function maj() {
  try {
    const mesures = await (await fetch("/mesures")).json();
    const groupes = {};
    for (const [topic, m] of Object.entries(mesures)) {
      const p = topic.split("/");  // salle/<binome>/climat/<mesure>
      (groupes[p[1]] = groupes[p[1]] || []).push([p.slice(3).join("/"), m]);
    }
    const contenu = document.getElementById("contenu"); contenu.replaceChildren();
    for (const binome of Object.keys(groupes).sort()) {
      contenu.append(el("h2", "", "salle/" + binome));
      const cartes = el("div", "cartes");
      for (const [nom, m] of groupes[binome].sort()) {
        const c = el("div", "carte");
        c.append(el("div", "nom", nom), el("div", "valeur", m.valeur + " " + m.unite),
                 el("div", "heure", new Date(m.horodatage).toLocaleTimeString("fr-FR")));
        cartes.append(c);
      }
      contenu.append(cartes);
    }
    document.getElementById("etat").textContent = Object.keys(mesures).length ? "Mis a jour a " + new Date().toLocaleTimeString("fr-FR") : "En attente de mesures...";
  } catch (e) { document.getElementById("etat").textContent = "Interface injoignable"; }
}
maj(); setInterval(maj, 2000);
</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/mesures":
            with verrou:
                corps, type_ = json.dumps(mesures).encode(), "application/json"
        elif self.path == "/":
            corps, type_ = PAGE.encode(), "text/html; charset=utf-8"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", type_)
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)

    def log_message(self, *args):  # pas de journal HTTP dans la console
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("broker", help="adresse IP du broker")
    parser.add_argument("--port", type=int, default=8000, help="port de la page web (defaut : 8000)")
    args = parser.parse_args()

    client = creer_client("afficheur", nom="interface")  # identifiant distinct pour cohabiter avec afficheur.py

    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code.is_failure:
            print(f"Connexion refusee par le broker : {reason_code}", file=sys.stderr)
        else:
            client.subscribe("salle/+/climat/#", qos=1)

    def on_message(client, userdata, msg):
        try:
            m = json.loads(msg.payload)
            mesure = {"valeur": m["valeur"], "unite": m["unite"], "horodatage": m["horodatage"]}
        except (ValueError, KeyError, TypeError):
            return  # message hors format : ignore
        with verrou:
            mesures[msg.topic] = mesure

    client.on_connect = on_connect
    client.on_message = on_message
    try:
        client.connect(args.broker, PORT)
    except OSError as erreur:
        sys.exit(f"Broker injoignable ({args.broker}:{PORT}) : {erreur}")
    client.loop_start()

    # Page servie uniquement sur ce poste (127.0.0.1)
    serveur = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Interface sur http://localhost:{args.port} - Ctrl+C pour arreter")
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
