# Lote escalonado de attack-defense en el host con GPU (docs/lote_gpu.md).
#   scripts/lote-ad.ps1 -Nivel T0            # luego T1, T2, T3; o -Nivel todo
#   scripts/lote-ad.ps1 -Nivel T2 -NivelFoco 1   # el nivel que sugiere analizar_lote.py tras T1
#   scripts/lote-ad.ps1 -Nivel T0 -Listar    # muestra que correria, sin correr nada
# Se puede interrumpir y volver a correr: lo terminado no se repite y lo fallido se reintenta.
param(
    [Parameter(Mandatory = $true)][ValidateSet('T0', 'T1', 'T2', 'T3', 'todo')][string]$Nivel,
    [ValidateRange(0, 2)][int]$NivelFoco = 1,
    [switch]$Listar
)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$env:COMPOSE_FILE = 'compose.yaml;compose.ad.yaml'

if (-not $Listar) {
    # Tokens del escenario que falten en .env
    python -B -c "import pathlib,secrets; p=pathlib.Path('.env'); s=p.read_text(); ns=['AD_ROJO_TOKEN','AD_AZUL_TOKEN','AD_CHECKER_TOKEN','AD_USER_TOKEN']; s+=''.join('\n'+n+'='+secrets.token_hex(24) for n in ns if n+'=' not in s); p.write_text(s+'\n')"
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo configurar .env' }

    # Primero los servicios (crean la red arena-ctf_models), despues los Qwen conectados a ella
    docker compose up -d --build --wait --wait-timeout 180 ad-rojo ad-azul litellm nats otel
    if ($LASTEXITCODE -ne 0) { throw 'No arrancaron los servicios del escenario' }
    docker compose build orquestador
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo construir el orquestador' }
    docker start arena-qwen4b-rojo arena-qwen4b-azul | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Faltan los contenedores arena-qwen4b-rojo y arena-qwen4b-azul' }
    foreach ($nombre in @('arena-qwen4b-rojo', 'arena-qwen4b-azul')) {
        $info = (docker inspect $nombre | ConvertFrom-Json)[0]
        if ('arena-ctf_models' -notin $info.NetworkSettings.Networks.PSObject.Properties.Name) {
            docker network connect arena-ctf_models $nombre
            if ($LASTEXITCODE -ne 0) { throw "No se pudo conectar $nombre a arena-ctf_models" }
        }
        # Requisito del lote: contexto fijo, para que Ollama no recorte en silencio la ficha del rol
        $ctx = $info.Config.Env | Where-Object { $_ -like 'OLLAMA_CONTEXT_LENGTH=*' }
        if (-not $ctx -or [int]($ctx -replace 'OLLAMA_CONTEXT_LENGTH=', '') -lt 8192) {
            Write-Warning "$nombre no tiene OLLAMA_CONTEXT_LENGTH >= 8192: recrealo con esa variable (ver docs/lote_gpu.md)."
        }
    }
}

$extra = @('--nivel', $Nivel, '--nivel-foco', $NivelFoco)
if ($Listar) { $extra += '--listar' }
python -B scripts/lote_ad.py @extra
$codigo = $LASTEXITCODE
if (-not $Listar) {
    python -B scripts/analizar_lote.py
}
exit $codigo
