# Abonne le compte "debug" a un topic et affiche les messages recus.
# Usage : .\tools\mqtt-sub.ps1 -BrokerHost 10.10.180.251 [-Topic "salle/#"] [-ClientId debug-sub-poste2]
param(
    [Parameter(Mandatory)] [string] $BrokerHost,
    [int]    $Port = 1883,
    [string] $Topic = "salle/#",
    [string] $ClientId = ""
)
$ErrorActionPreference = "Stop"
# Identifiant client en ASCII uniquement : un nom de PC accentue (ex. PC-MATHEO avec accent) est transmis en ANSI
# par Windows PowerShell, n'est pas de l'UTF-8 valide, et mosquitto_sub abandonne sans message (code 1).
if (-not $ClientId) { $ClientId = "debug-sub-" + ($env:COMPUTERNAME.Normalize([Text.NormalizationForm]::FormD) -replace '[^A-Za-z0-9_-]', '') }
$envFile = Join-Path $PSScriptRoot "..\.env"
if (-not (Test-Path $envFile)) { throw "Fichier .env introuvable ($envFile) : demandez-le a votre binome." }
$cfg = @{}
Get-Content $envFile | Where-Object { $_ -match '^MQTT_\w+=' } | ForEach-Object { $k, $v = $_ -split '=', 2; $cfg[$k] = $v }

$exe = "mosquitto_sub"
if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { $exe = "C:\Program Files\mosquitto\mosquitto_sub.exe" }

Write-Host "Abonnement a '$Topic' sur ${BrokerHost}:$Port (client $ClientId) - Ctrl+C pour arreter"
& $exe -h $BrokerHost -p $Port -i $ClientId -u $cfg.MQTT_USER_DEBUG -P $cfg.MQTT_PASS_DEBUG -t $Topic -v

