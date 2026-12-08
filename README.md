# Exercice 1 — Un broker MQTT et deux applications console

> État : **broker, émetteur, afficheur et interface web fonctionnels**. Entre les deux postes : réception validée (poste Windows abonné au broker hébergé sous Linux) ; publication depuis le poste Windows et applications Python côté Windows restent à tester.

## Arborescence

```
broker/
  mosquitto.conf   configuration du broker
  acl              droits par utilisateur
  passwd           mots de passe hachés (non versionné)
  mosquitto.log    journal du broker (non versionné)
tools/
  mqtt-sub.ps1     abonné de debug (compte "debug", lit .env)
  mqtt-pub.ps1     publication de debug (compte "debug", lit .env)
emetteur.py        application émettrice (mesures simulées)
afficheur.py       application d'affichage
interface.py       interface web (dernières mesures dans le navigateur)
config.py          lecture du .env et création du client MQTT (commun aux applications)
.env               identifiants en clair (non versionné, à transmettre au binôme en privé)
```

---

## 1. Le broker

### Installation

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

### Sur quel port écoute-t-il, et comment l'a-t-on vérifié ?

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

1. **Les topics** — _proposition à valider_ : un topic par mesure, `salle/<binome>/climat/temperature`, `…/humidite`, `…/pression`. Permet de s'abonner à une seule mesure ou à toutes avec `salle/<binome>/climat/#`, et le retain garde la dernière valeur **de chaque** mesure.
2. **Le format du message** — _proposition à valider_ : JSON `{"valeur": 21.4, "unite": "°C", "horodatage": "2026-12-08T13:40:00Z"}`. L'unité et l'heure de la mesure voyagent avec la valeur : le message se suffit à lui-même.
3. **Le dernier message connu** — _proposition à valider_ : publication avec **retain**, l'afficheur affiche tout de suite la dernière mesure en démarrant. (Le broker les garde en mémoire : `persistence false`.)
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

## 4. Lancer l'émetteur

```bash
python emetteur.py <IP_DU_BROKER> [--binome NOM] [--periode SECONDES]
```

Se connecte avec le compte `emetteur` et publie toutes les 5 secondes (par défaut) une température, une humidité et une pression **simulées** sur `salle/<binome>/climat/<mesure>` (binôme par défaut : `demo`), en JSON, avec retain. Ctrl+C pour arrêter.

## 5. Lancer l'afficheur

```bash
python afficheur.py <IP_DU_BROKER> [--topic "salle/+/climat/#"]
```

Se connecte avec le compte `afficheur` et affiche chaque mesure reçue ; les dernières valeurs connues arrivent dès le démarrage, marquées `(retenu)` :

```
[2026-12-08T14:34:18Z] salle/demo/climat/temperature : 19.7 °C (retenu)
[2026-12-08T14:34:20Z] salle/demo/climat/humidite : 48.0 %
```

## 6. Interface web (en plus du sujet)

```bash
python interface.py <IP_DU_BROKER> [--port 8000]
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
