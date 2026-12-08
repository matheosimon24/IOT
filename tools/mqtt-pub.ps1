# Publie un message avec le compte "debug".
# Usage : .\tools\mqtt-pub.ps1 -BrokerHost 10.10.180.251 -Topic salle/test/climat/ping -Message "bonjour" [-Retain]
param(
    [Parameter(Mandatory)] [string] $BrokerHost,
    [int]    $Port = 1883,
    [string] $Topic = "salle/test/climat/ping",
    [string] $Message = "",
    [string] $ClientId = "",
    [switch] $Retain
)
$ErrorActionPreference = "Stop"
# Identifiant client en ASCII uniquement : un nom de PC accentue (ex. PC-MATHEO avec accent) est transmis en ANSI
# par Windows PowerShell, n'est pas de l'UTF-8 valide, et mosquitto_pub abandonne sans message (code 1).
if (-not $ClientId) { $ClientId = "debug-pub-" + ($env:COMPUTERNAME.Normalize([Text.NormalizationForm]::FormD) -replace '[^A-Za-z0-9_-]', '') }
if (-not $Message) { $Message = "ping depuis $ClientId" }
$envFile = Join-Path $PSScriptRoot "..\.env"
if (-not (Test-Path $envFile)) { throw "Fichier .env introuvable ($envFile) : demandez-le a votre binome." }
$cfg = @{}
Get-Content $envFile | Where-Object { $_ -match '^MQTT_\w+=' } | ForEach-Object { $k, $v = $_ -split '=', 2; $cfg[$k] = $v }

$exe = "mosquitto_pub"
if (-not (Get-Command $exe -ErrorAction SilentlyContinue)) { $exe = "C:\Program Files\mosquitto\mosquitto_pub.exe" }

$extra = @()
if ($Retain) { $extra += "-r" }
& $exe -h $BrokerHost -p $Port -i $ClientId -u $cfg.MQTT_USER_DEBUG -P $cfg.MQTT_PASS_DEBUG -t $Topic -m $Message @extra
if ($LASTEXITCODE -eq 0) { Write-Host "Publie sur $Topic : $Message" }


