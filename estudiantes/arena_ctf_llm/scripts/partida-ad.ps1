param(
    [ValidateRange(5,300)][int]$Segundos = 30,
    [ValidateRange(1,5)][int]$Rondas = 2,
    [switch]$Reiniciar,
    [switch]$Baseline
)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
python -B -c "import pathlib,secrets; p=pathlib.Path('.env'); s=p.read_text(); ns=['AD_ROJO_TOKEN','AD_AZUL_TOKEN','AD_CHECKER_TOKEN']; s+=''.join('\n'+n+'='+secrets.token_hex(24) for n in ns if n+'=' not in s); p.write_text(s+'\n')"
if ($LASTEXITCODE -ne 0) { throw 'No se pudo configurar .env' }
docker start arena-qwen4b-rojo arena-qwen4b-azul
if ($LASTEXITCODE -ne 0) { throw 'Faltan los contenedores Qwen3 4B locales' }
foreach ($nombre in @('arena-qwen4b-rojo','arena-qwen4b-azul')) {
    $inspeccion = docker inspect $nombre | ConvertFrom-Json
    if ('arena-ctf_models' -notin $inspeccion[0].NetworkSettings.Networks.PSObject.Properties.Name) {
        docker network connect arena-ctf_models $nombre
        if ($LASTEXITCODE -ne 0) { throw "No se pudo conectar $nombre" }
    }
}
$dc = @('-f','compose.yaml','-f','compose.ad.yaml')
docker compose @dc up -d --build --wait --wait-timeout 180 ad-rojo ad-azul litellm nats otel
if ($LASTEXITCODE -ne 0) { throw 'No arrancaron los servicios CTF' }
$extra = @()
if ($Baseline) { $extra += '--baseline' }
docker compose @dc run --rm --no-deps orquestador python /ctf/partida.py --segundos $Segundos --rondas $Rondas @extra
if ($LASTEXITCODE -ne 0) { throw 'La partida falló' }
