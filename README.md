# Exercice 1 â€” Un broker MQTT et deux applications console

> Document rempli au fur et Ã  mesure. Ã‰tat : **broker installÃ©, configurÃ© et validÃ© en local** ; test depuis le 2áµ‰ poste et applications Ã  venir.

## Arborescence

```
broker/
  mosquitto.conf   configuration du broker
  acl              droits par utilisateur
  passwd           mots de passe hachÃ©s (non versionnÃ©)
  mosquitto.log    journal du broker (non versionnÃ©)
tools/
  mqtt-sub.ps1     abonnÃ© de debug (compte "debug", lit .env)
  mqtt-pub.ps1     publication de debug (compte "debug", lit .env)
.env               identifiants en clair (non versionnÃ©, Ã  transmettre au binÃ´me en privÃ©)
```

---

## 1. Le broker

### Installation

Poste hÃ´te : Windows 11, Mosquitto **2.1.4** installÃ© directement sous Windows (pas WSL : un broker dans WSL n'est pas joignable depuis un autre poste sans rÃ©glage supplÃ©mentaire).

```powershell
winget install --id EclipseFoundation.Mosquitto -e
```

L'installeur crÃ©e un service Windows `mosquitto` qui Ã©coute **uniquement sur `127.0.0.1:1883`** (configuration par dÃ©faut de Mosquitto 2.x : sans `listener` explicite, il refuse le rÃ©seau). On a constatÃ© :

```
TCP    127.0.0.1:1883    0.0.0.0:0    LISTENING
TCP    [::1]:1883        [::]:0       LISTENING
```

Ce service est arrÃªtÃ© et passÃ© en dÃ©marrage manuel pour libÃ©rer le port, puis on lance le broker avec **notre** configuration (commandes en administrateur) :

```powershell
Stop-Service mosquitto
Set-Service mosquitto -StartupType Manual
```

### Configuration ajoutÃ©e (`broker/mosquitto.conf`)

| Directive | Pourquoi |
|---|---|
| `listener 1883 0.0.0.0` | Ã©coute sur toutes les interfaces : ouvre le broker au rÃ©seau de la salle |
| `allow_anonymous false` | toute connexion doit fournir un utilisateur et un mot de passe |
| `password_file â€¦/broker/passwd` | comptes `emetteur`, `afficheur`, `debug` (mots de passe hachÃ©s) |
| `acl_file â€¦/broker/acl` | chaque compte n'a accÃ¨s qu'Ã  ce dont il a besoin (voir ci-dessous) |
| `log_dest stdout` + `log_dest file â€¦` , `log_type all`, `connection_messages true` | journal de chaque connexion, refus, dÃ©connexion |
| `persistence false` | les messages retenus sont gardÃ©s en mÃ©moire seulement (perdus au redÃ©marrage du broker, acceptable ici) |

ACL (`broker/acl`) :

| Utilisateur | Droit | Topics |
|---|---|---|
| `emetteur` | Ã©criture seule | `salle/+/climat/#` |
| `afficheur` | lecture seule | `salle/+/climat/#` |
| `debug` | lecture + Ã©criture | `salle/#` (pour `mosquitto_pub` / `mosquitto_sub`) |

CrÃ©ation des comptes (les mots de passe sont gÃ©nÃ©rÃ©s alÃ©atoirement et rangÃ©s dans `.env`) :

```powershell
& "C:\Program Files\mosquitto\mosquitto_passwd.exe" -c -b broker\passwd emetteur <mot_de_passe>
& "C:\Program Files\mosquitto\mosquitto_passwd.exe" -b broker\passwd afficheur <mot_de_passe>
& "C:\Program Files\mosquitto\mosquitto_passwd.exe" -b broker\passwd debug <mot_de_passe>
```

### Pare-feu Windows

Le rÃ©seau Wi-Fi de la salle est classÃ© **Public** par Windows. RÃ¨gle entrante ajoutÃ©e (en administrateur), limitÃ©e au sous-rÃ©seau local :

```powershell
New-NetFirewallRule -DisplayName "Mosquitto MQTT 1883 (exercice IOT)" -Direction Inbound -Protocol TCP -LocalPort 1883 -Action Allow -Profile Any -RemoteAddress LocalSubnet
```

### Lancement

Depuis la racine du projet :

```powershell
& "C:\Program Files\mosquitto\mosquitto.exe" -c broker\mosquitto.conf -v
```

### Sur quel port Ã©coute-t-il, et comment l'a-t-on vÃ©rifiÃ© ?

**Port TCP 1883, sur toutes les interfaces IPv4** (adresse du poste sur le Wi-Fi de la salle au moment du test : `10.10.180.251`, Ã  revÃ©rifier avec `ipconfig`).

VÃ©rifications :

1. Journal au dÃ©marrage : `Opening ipv4 listen socket on port 1883.`
2. `netstat -ano | findstr :1883` â†’ `TCP 0.0.0.0:1883 0.0.0.0:0 LISTENING` (et non plus `127.0.0.1`).
3. `Test-NetConnection 10.10.180.251 -Port 1883` â†’ `True` (via l'IP rÃ©seau, pas `localhost`).
4. Connexion anonyme â†’ refusÃ©e : `Connection Refused: not authorised`.
5. Aller-retour avec le compte `debug` et un message retenu :
   ```powershell
   mosquitto_pub -h 10.10.180.251 -u debug -P <mdp> -r -t salle/test/climat/ping -m hello
   mosquitto_sub -h 10.10.180.251 -u debug -P <mdp> -t "salle/#" -v
   # â†’ salle/test/climat/ping hello
   ```

### Validation en ligne de commande depuis les deux postes

Deux scripts Ã©vitent de taper le mot de passe : ils lisent le compte `debug` dans `.env`.

```powershell
# s'abonner (Ctrl+C pour arrÃªter)
powershell -ExecutionPolicy Bypass -File .\tools\mqtt-sub.ps1 -BrokerHost <IP_DU_BROKER>
# publier
powershell -ExecutionPolicy Bypass -File .\tools\mqtt-pub.ps1 -BrokerHost <IP_DU_BROKER> -Message "bonjour"
```

**Poste broker â†’ lui-mÃªme (via l'IP rÃ©seau)** : âœ… validÃ©, `salle/test/climat/ping ping depuis debug-pub-PC-MATHO` reÃ§u.

**Poste binÃ´me** (Ã  faire) :

1. Installer les clients : `winget install --id EclipseFoundation.Mosquitto -e` (Windows ; **ne pas** dÃ©marrer le service, seuls `mosquitto_pub`/`mosquitto_sub` servent) ou `brew install mosquitto` (macOS) / `sudo apt install mosquitto-clients` (Linux).
2. RÃ©cupÃ©rer le dossier `tools/` et le fichier `.env` (par un canal privÃ©), sur le mÃªme Wi-Fi, VPN coupÃ©.
3. JoignabilitÃ© : `Test-NetConnection <IP_DU_BROKER> -Port 1883` doit rÃ©pondre `TcpTestSucceeded : True`.
4. Sens binÃ´me â†’ broker : sur le binÃ´me `mqtt-pub.ps1`, le message doit apparaÃ®tre dans l'abonnÃ© du poste broker.
5. Sens broker â†’ binÃ´me : sur le binÃ´me `mqtt-sub.ps1`, puis publier depuis le poste broker.
6. Dans le journal du broker, on doit voir `New client connected from <IP_DU_BINOME> â€¦ u'debug'`.

Si rien ne passe : journal du broker, pare-feu, VPN actif, mÃªme rÃ©seau Wi-Fi ? (Un rÃ©seau d'Ã©cole peut aussi isoler les clients Wi-Fi entre eux : dans ce cas, partage de connexion depuis un tÃ©lÃ©phone.)

### PiÃ¨ge rencontrÃ© : identifiant client accentuÃ©

Premier essai avec un identifiant construit Ã  partir du nom du PC (qui contient un accent) : `mosquitto_pub` s'arrÃªtait **sans aucun message**, code de sortie 1, et le broker ne voyait mÃªme pas la connexion. Windows PowerShell 5.1 transmet l'argument dans l'encodage ANSI, ce n'est donc pas de l'UTF-8 valide, et le client l'abandonne. Solution : identifiants client **en ASCII uniquement** (les scripts retirent accents et caractÃ¨res spÃ©ciaux). Ã€ retenir pour nos applications.

---

## 2. Les dÃ©cisions prises Ã  deux

1. **Les topics** â€” _proposition Ã  valider_ : un topic par mesure, `salle/<binome>/climat/temperature`, `â€¦/humidite`, `â€¦/pression`. Permet de s'abonner Ã  une seule mesure ou Ã  toutes avec `salle/<binome>/climat/#`, et le retain garde la derniÃ¨re valeur **de chaque** mesure.
2. **Le format du message** â€” _proposition Ã  valider_ : JSON `{"valeur": 21.4, "unite": "Â°C", "horodatage": "2026-12-08T13:40:00Z"}`. L'unitÃ© et l'heure de la mesure voyagent avec la valeur : le message se suffit Ã  lui-mÃªme.
3. **Le dernier message connu** â€” _proposition Ã  valider_ : publication avec **retain**, l'afficheur affiche tout de suite la derniÃ¨re mesure en dÃ©marrant. (Le broker les garde en mÃ©moire : `persistence false`.)
4. **L'accÃ¨s au broker** â€” **dÃ©cidÃ©** : protÃ©gÃ©. Pas d'anonyme, un compte par application, ACL qui limite l'Ã©metteur Ã  l'Ã©criture et l'afficheur Ã  la lecture, pare-feu limitÃ© au sous-rÃ©seau local.
   Risque acceptÃ© : le trafic n'est **pas chiffrÃ©** (pas de TLS), donc les mots de passe et les mesures circulent en clair sur le Wi-Fi de la salle. Acceptable pour des donnÃ©es simulÃ©es sans valeur, pas pour un vrai dÃ©ploiement.
5. _(Le sujet annonce cinq dÃ©cisions mais n'en liste que quatre â€” Ã  clarifier.)_

---

## 3. Installer les dÃ©pendances

_Ã€ complÃ©ter._

## 4. Lancer l'Ã©metteur

_Ã€ complÃ©ter._

## 5. Lancer l'afficheur

_Ã€ complÃ©ter._

