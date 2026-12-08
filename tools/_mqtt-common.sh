# Commun a mqtt-sub.sh / mqtt-pub.sh / broker-local.sh (Linux / macOS). A "sourcer", pas a lancer.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$ROOT/.env"
IMAGE="eclipse-mosquitto:2"

[ -f "$ENV_FILE" ] || { echo "Fichier .env introuvable ($ENV_FILE) : demandez-le a votre binome." >&2; exit 1; }

# Lit une cle MQTT_* du .env (tolere les fins de ligne Windows et un BOM)
env_get() { sed -e '1s/^\xEF\xBB\xBF//' -e 's/\r$//' "$ENV_FILE" | awk -F= -v k="$1" '$1==k { sub(/^[^=]*=/, ""); print; exit }'; }

# Identifiant client en ASCII uniquement (meme regle que les scripts PowerShell)
ascii_id() { printf '%s' "$1" | iconv -f utf-8 -t ascii//TRANSLIT 2>/dev/null | tr -cd 'A-Za-z0-9_-'; }

# Lance un outil mosquitto : binaire installe si present, sinon image Docker (reseau de l'hote)
mosq() {
    local tool="$1"; shift
    if command -v "$tool" >/dev/null 2>&1; then
        "$tool" "$@"
    elif command -v docker >/dev/null 2>&1; then
        docker run --rm -i --network host "$IMAGE" "$tool" "$@"
    else
        echo "$tool introuvable : sudo apt install mosquitto-clients (ou installer Docker)." >&2; exit 1
    fi
}
