# Exercice 1 — Un broker MQTT et deux applications console

> **État**
> - ✅ Broker Windows et broker Linux configurés à l'identique (authentification, ACL), joignables sur le réseau.
> - ✅ Émetteur, afficheur et interface web fonctionnels, testés sous Windows (connexion, erreurs, Ctrl+C).
> - ✅ Entre les deux postes : le poste Windows reçoit les mesures du broker Linux (`mosquitto_sub`).
> - ⏳ À faire : afficheur Windows sur le broker Linux avec l'émetteur du binôme ; publication depuis le poste Windows ; vérification du port côté Linux ; 5ᵉ décision.

## Arborescence

```
broker/
  mosquitto.conf          configuration du broker Windows
  mosquitto.docker.conf   même configuration pour le broker Linux (Docker)
  acl                     droits par utilisateur (commun aux deux brokers)
  passwd                  mots de passe hachés (non versionné)
  mosquitto.log           journal du broker Windows (non versionné)
tools/
  mqtt-sub.ps1 / .sh      abonné de debug (compte "debug", lit .env) — Windows / Linux
  mqtt-pub.ps1 / .sh      publication de debug (compte "debug", lit .env) — Windows / Linux
  broker-local.sh         lance le broker Linux dans Docker
  _mqtt-common.sh         fonctions communes aux scripts .sh
emetteur.py               application émettrice (mesures simulées)
afficheur.py              application d'affichage
interface.py              interface web (dernières mesures dans le navigateur), en plus du sujet
config.py                 réglages (arguments, variables d'environnement, .env) et client MQTT communs
requirements.txt          dépendance Python (paho-mqtt)
.env                      identifiants en clair (non versionné, à transmettre au binôme en privé)
```

---

## 1. Le broker

### Deux brokers possibles, même configuration

| | Poste Linux (binôme) | Poste Windows |
|---|---|---|
| Rôle | **broker utilisé pour la démo** (`172.20.10.3:1883` sur le partage de connexion) | broker de secours, et tests en local |
| Installation | Docker, image `eclipse-mosquitto:2` (section 7) | Mosquitto 2.1.4 natif (ci-dessous) |
| Configuration | `broker/mosquitto.docker.conf` | `broker/mosquitto.conf` |
| Comptes / droits | mêmes comptes (générés depuis `.env`), même `broker/acl` | idem |

Les deux fichiers de configuration ont les mêmes directives ; seuls les chemins changent. Les applications ne savent pas lequel tourne : seule l'adresse passée en argument (ou dans `MQTT_BROKER`) change.

L'afficheur tourne sur le poste qui **n'héberge pas** le broker : avec le broker Linux, c'est le poste Windows.

### Installation (poste Windows)

Poste hôte : Windows 11, Mosquitto **2.1.4** installé directement sous Windows (pas WSL : un broker dans WSL n'est pas joignable depuis un autre poste sans réglage supplémentaire).

```powershell
winget install --id EclipseFoundation.Mosquitto -e
```

L'installeur crée un service Windows `mosquitto` qui écoute **uniquement sur `127.0.0.1:1883`** (configuration par défaut de Mosquitto 2.x : sans `listener` explicite, il refuse le réseau). On a constaté :

```
TCP    127.0.0.1:1883    0.0.0.0:0    LISTENING
TCP    [::1]:1883        [::]:0       LISTENING
```

Ce service est arrêté et passé en démarrage manuel pour libérer le port, puis on lance le broker avec **notre** configuration (commandes en administrateur) :

```powershell
Stop-Service mosquitto
Set-Service mosquitto -StartupType Manual
```

### Configuration ajoutée (`broker/mosquitto.conf`)

| Directive | Pourquoi |
|---|---|
| `listener 1883 0.0.0.0` | écoute sur toutes les interfaces : ouvre le broker au réseau de la salle |
| `allow_anonymous false` | toute connexion doit fournir un utilisateur et un mot de passe |
| `password_file …/broker/passwd` | comptes `emetteur`, `afficheur`, `debug` (mots de passe hachés) |
| `acl_file …/broker/acl` | chaque compte n'a accès qu'à ce dont il a besoin (voir ci-dessous) |
| `log_dest stdout` + `log_dest file …` , `log_type all`, `connection_messages true` | journal de chaque connexion, refus, déconnexion |
| `persistence false` | les messages retenus sont gardés en mémoire seulement (perdus au redémarrage du broker, acceptable ici) |

ACL (`broker/acl`) :

| Utilisateur | Droit | Topics |
|---|---|---|
| `emetteur` | écriture seule | `salle/+/climat/#` |
| `afficheur` | lecture seule | `salle/+/climat/#` |
| `debug` | lecture + écriture | `salle/#` (pour `mosquitto_pub` / `mosquitto_sub`) |

Création des comptes (les mots de passe sont générés aléatoirement et rangés dans `.env`) :

```powershell
& "C:\Program Files\mosquitto\mosquitto_passwd.exe" -c -b broker\passwd emetteur <mot_de_passe>
& "C:\Program Files\mosquitto\mosquitto_passwd.exe" -b broker\passwd afficheur <mot_de_passe>
& "C:\Program Files\mosquitto\mosquitto_passwd.exe" -b broker\passwd debug <mot_de_passe>
```

### Pare-feu Windows

Le réseau Wi-Fi de la salle est classé **Public** par Windows. Règle entrante ajoutée (en administrateur), limitée au sous-réseau local :

```powershell
New-NetFirewallRule -DisplayName "Mosquitto MQTT 1883 (exercice IOT)" -Direction Inbound -Protocol TCP -LocalPort 1883 -Action Allow -Profile Any -RemoteAddress LocalSubnet
```

### Lancement

Depuis la racine du projet :

```powershell
& "C:\Program Files\mosquitto\mosquitto.exe" -c broker\mosquitto.conf -v
```

### Sur quel port écoute le broker Windows, et comment l'a-t-on vérifié ?

**Port TCP 1883, sur toutes les interfaces IPv4** (adresse du poste sur le Wi-Fi de la salle au moment du test : `10.10.180.251`, à revérifier avec `ipconfig`).

Vérifications :

1. Journal au démarrage : `Opening ipv4 listen socket on port 1883.`
2. `netstat -ano | findstr :1883` → `TCP 0.0.0.0:1883 0.0.0.0:0 LISTENING` (et non plus `127.0.0.1`).
3. `Test-NetConnection 10.10.180.251 -Port 1883` → `True` (via l'IP réseau, pas `localhost`).
4. Connexion anonyme → refusée : `Connection Refused: not authorised`.
5. Aller-retour avec le compte `debug` et un message retenu :
   ```powershell
   mosquitto_pub -h 10.10.180.251 -u debug -P <mdp> -r -t salle/test/climat/ping -m hello
   mosquitto_sub -h 10.10.180.251 -u debug -P <mdp> -t "salle/#" -v
   # → salle/test/climat/ping hello
   ```

### Validation en ligne de commande depuis les deux postes

Deux scripts évitent de taper le mot de passe : ils lisent le compte `debug` dans `.env`.

```powershell
# s'abonner (Ctrl+C pour arrêter)
powershell -ExecutionPolicy Bypass -File .\tools\mqtt-sub.ps1 -BrokerHost <IP_DU_BROKER>
# publier
powershell -ExecutionPolicy Bypass -File .\tools\mqtt-pub.ps1 -BrokerHost <IP_DU_BROKER> -Message "bonjour"
```

**Poste broker → lui-même (via l'IP réseau)** : ✅ validé, `salle/test/climat/ping ping depuis debug-pub-PC-MATHO` reçu.

**Entre les deux postes** (broker hébergé sur le poste Linux via `tools/broker-local.sh`, les deux postes sur le même partage de connexion) : ✅ sens broker → binôme validé. Le poste Windows s'abonne avec `mqtt-sub.ps1` (journal du broker : `New client connected … as debug-sub-PC-MATHO … u'debug'`) et reçoit les mesures `salle/hugo/climat/…` de l'émetteur. Sens binôme → broker : à faire.

**Procédure pour le poste binôme** :

1. Installer les clients : `winget install --id EclipseFoundation.Mosquitto -e` (Windows ; **ne pas** démarrer le service, seuls `mosquitto_pub`/`mosquitto_sub` servent) ou `brew install mosquitto` (macOS) / `sudo apt install mosquitto-clients` (Linux).
2. Récupérer le dossier `tools/` et le fichier `.env` (par un canal privé), sur le même Wi-Fi, VPN coupé.
3. Joignabilité : `Test-NetConnection <IP_DU_BROKER> -Port 1883` doit répondre `TcpTestSucceeded : True`.
4. Sens binôme → broker : sur le binôme `mqtt-pub.ps1`, le message doit apparaître dans l'abonné du poste broker.
5. Sens broker → binôme : sur le binôme `mqtt-sub.ps1`, puis publier depuis le poste broker.
6. Dans le journal du broker, on doit voir `New client connected from <IP_DU_BINOME> … u'debug'`.

Si rien ne passe : journal du broker, pare-feu, VPN actif, même réseau Wi-Fi ? (Un réseau d'école peut aussi isoler les clients Wi-Fi entre eux : dans ce cas, partage de connexion depuis un téléphone.)

### Piège rencontré : identifiant client accentué

Premier essai avec un identifiant construit à partir du nom du PC (qui contient un accent) : `mosquitto_pub` s'arrêtait **sans aucun message**, code de sortie 1, et le broker ne voyait même pas la connexion. Windows PowerShell 5.1 transmet l'argument dans l'encodage ANSI, ce n'est donc pas de l'UTF-8 valide, et le client l'abandonne. Solution : identifiants client **en ASCII uniquement** (les scripts retirent accents et caractères spéciaux). À retenir pour nos applications.

---

## 2. Les décisions prises à deux

1. **Les topics** — **décidé** : un topic par mesure, `salle/<binome>/climat/temperature`, `…/humidite`, `…/pression`. On peut s'abonner à une seule mesure ou à toutes avec `salle/<binome>/climat/#` ; le nom de la mesure est dans le topic, donc le broker (ACL, retain) et les abonnés la distinguent sans lire le message ; le retain garde la dernière valeur **de chaque** mesure (avec un seul topic, il n'en garderait qu'un message).
2. **Le format du message** — **décidé** : JSON `{"valeur": 21.4, "unite": "°C", "horodatage": "2026-12-08T13:40:00Z"}`. Lisible par un humain et par n'importe quel langage. L'unité et l'heure de la mesure voyagent avec la valeur : le message se suffit à lui-même. L'heure est en UTC (ISO 8601, suffixe `Z`) pour ne pas dépendre du fuseau de l'émetteur ; l'afficheur la convertit en heure locale.
3. **Le dernier message connu** — **décidé** : publication avec **retain**, l'afficheur affiche tout de suite la dernière mesure en démarrant, marquée « dernière valeur connue, mesurée à … » pour qu'on ne la confonde pas avec une mesure fraîche. (Le broker les garde en mémoire : `persistence false`, elles sont perdues s'il redémarre.)
   **QoS 1** (au moins une fois) à l'émission et à l'abonnement : une mesure n'est pas perdue sur une coupure brève du Wi-Fi ; un éventuel doublon est sans conséquence pour un affichage. QoS 2 serait plus lourd pour rien.
4. **L'accès au broker** — **décidé** : protégé. Pas d'anonyme, un compte par application, ACL qui limite l'émetteur à l'écriture et l'afficheur à la lecture, pare-feu limité au sous-réseau local.
   Risque accepté : le trafic n'est **pas chiffré** (pas de TLS), donc les mots de passe et les mesures circulent en clair sur le Wi-Fi de la salle. Acceptable pour des données simulées sans valeur, pas pour un vrai déploiement.
5. _(Le sujet annonce cinq décisions mais n'en liste que quatre — à clarifier.)_

---

## 3. Installer les dépendances

Les deux applications sont en Python 3 (≥ 3.9) et n'ont qu'une dépendance, `paho-mqtt` (voir `requirements.txt`). Il faut aussi le fichier `.env` à la racine du projet.

```bash
# Linux / macOS
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

```powershell
# Windows
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

Dans la suite, `python` désigne celui du venv (`.venv/bin/python` ou `.venv\Scripts\python`).

### Configuration sans toucher au code

L'adresse du broker, son port et le nom du binôme (donc le préfixe `salle/<binome>/climat/`) se règlent, par ordre de priorité :

| Réglage | Argument | Variable d'environnement ou ligne du `.env` | Défaut |
|---|---|---|---|
| adresse du broker | 1er argument | `MQTT_BROKER` | _(obligatoire)_ |
| port du broker | `--port-mqtt` | `MQTT_PORT` | `1883` |
| nom du binôme | `--binome` | `MQTT_BINOME` | `demo` |

Exemple : ajouter `MQTT_BROKER=172.20.10.3` et `MQTT_BINOME=<nom>` dans le `.env` permet ensuite de lancer simplement `python emetteur.py` et `python afficheur.py`.

Chaque application a son propre identifiant client : `emetteur-<poste>`, `afficheur-<poste>`, `interface-<poste>` (nom du poste réduit à l'ASCII).

## 4. Lancer l'émetteur

```bash
python emetteur.py <IP_DU_BROKER> [--port-mqtt PORT] [--binome NOM] [--periode SECONDES]
```

Se connecte avec le compte `emetteur`, attend que le broker accepte la connexion, puis publie toutes les 5 secondes (par défaut) une température, une humidité et une pression **simulées** sur `salle/<binome>/climat/<mesure>`, en JSON, avec retain et QoS 1. Chaque envoi est affiché dans la console. Ctrl+C pour arrêter.

## 5. Lancer l'afficheur

À lancer sur le poste qui n'héberge pas le broker.

```bash
python afficheur.py <IP_DU_BROKER> [--port-mqtt PORT] [--binome NOM] [--tous]
```

Se connecte avec le compte `afficheur`, s'abonne à `salle/<binome>/climat/#` (ou à tous les binômes avec `--tous`) et affiche chaque mesure reçue avec l'**heure de réception**, le nom de la mesure, la valeur et son unité. Les dernières valeurs connues (retain) arrivent dès le démarrage :

```
Connecte a 127.0.0.1:1883, ecoute de salle/testwin/climat/# - Ctrl+C pour arreter
16:43:51  Température     21.2 °C   (derniere valeur connue, mesuree a 16:43:48)
16:43:51  Humidité        44.0 %   (derniere valeur connue, mesuree a 16:43:48)
16:43:51  Pression      1009.4 hPa   (derniere valeur connue, mesuree a 16:43:48)
16:43:54  Température     22.4 °C
16:43:54  Humidité        40.4 %
16:43:54  Pression      1017.3 hPa
```

### Comportement en cas d'erreur (testé sous Windows)

| Situation | Message affiché (code de sortie 1) |
|---|---|
| pas d'adresse de broker | `error: adresse du broker manquante : la passer en argument ou dans MQTT_BROKER` |
| broker arrêté / mauvais port | `Broker injoignable (127.0.0.1:1999) : [WinError 10061] Aucune connexion n'a pu être établie…` |
| adresse inconnue | `Broker injoignable (hote-inexistant.invalid:1883) : [Errno 11001] getaddrinfo failed` |
| mauvais mot de passe | `Connexion refusee par le broker : Not authorized` (l'émetteur ne publie rien) |
| broker muet | `Pas de reponse du broker … apres 10 s.` (émetteur) |
| `.env` absent ou incomplet | `Fichier .env introuvable …` / `Identifiants … absents du fichier .env.` |
| Ctrl+C | `Arret de l'emetteur.` / `Arret de l'afficheur.` après déconnexion propre |

## 6. Interface web (en plus du sujet)

```bash
python interface.py <IP_DU_BROKER> [--port-mqtt PORT] [--port 8000]
```

Puis ouvrir <http://localhost:8000> : une carte par mesure, regroupées par binôme, rafraîchies toutes les 2 secondes. Utilise le compte `afficheur` (lecture seule) et n'est servie que sur le poste qui la lance (`127.0.0.1`).

## 7. Broker et outils de debug sous Linux

La configuration `broker/mosquitto.conf` contient des chemins Windows. Pour héberger le broker sur un poste Linux (Docker requis), avec les mêmes comptes (lus dans `.env`) et la même ACL :

```bash
./tools/broker-local.sh                        # broker sur le port 1883, Ctrl+C pour arrêter
./tools/mqtt-sub.sh <IP_DU_BROKER>             # équivalent de mqtt-sub.ps1
./tools/mqtt-pub.sh <IP_DU_BROKER> "bonjour"   # équivalent de mqtt-pub.ps1
```

Les scripts utilisent `mosquitto_pub` / `mosquitto_sub` s'ils sont installés, sinon l'image Docker `eclipse-mosquitto:2`.

`broker-local.sh` régénère à chaque lancement le fichier de mots de passe hachés à partir du `.env` (les mots de passe passent par l'environnement du conteneur, jamais en argument), copie `broker/acl` et `broker/mosquitto.docker.conf` dans un dossier temporaire, puis lance le conteneur avec `-p 1883:1883` : Docker publie le port sur toutes les interfaces du poste.

### Sur quel port écoute le broker Linux, et comment le vérifier ?

**Port TCP 1883**, publié par Docker sur toutes les interfaces (`0.0.0.0:1883`), et `listener 1883 0.0.0.0` dans le conteneur.

Vérifications à faire sur le poste Linux, broker lancé (_résultats à recopier ici_) :

1. Journal au démarrage : `Opening ipv4 listen socket on port 1883.`
2. `docker ps --filter name=iot-mosquitto` → colonne PORTS : `0.0.0.0:1883->1883/tcp`
3. `ss -ltn | grep 1883` → `LISTEN … 0.0.0.0:1883`
4. Pare-feu : si `ufw` est actif, `sudo ufw allow from 172.20.10.0/28 to any port 1883 proto tcp`. (Attention : les règles publiées par Docker passent souvent **avant** `ufw` ; le port peut donc être ouvert même sans cette règle.)
5. Depuis le poste Windows : `Test-NetConnection 172.20.10.3 -Port 1883` → `TcpTestSucceeded : True` (✅ constaté le 08/12/2026).
6. Connexion anonyme refusée : `mosquitto_sub -h 172.20.10.3 -t "salle/#"` → `Connection Refused: not authorised`.
