<#
.SYNOPSIS
  Lanza o retoma una corrida del bot genético de GangFight.
.EXAMPLE
  .\training\evolution\evolve.ps1 -RunId principal-s41
  .\training\evolution\evolve.ps1 -RunId principal-s41 -Pause
#>
param(
    [Parameter(Mandatory = $true)][string]$RunId,
    [int]$Population = 32,
    [int]$Rounds = 8,
    [int]$Generations = 400,
    [int]$Arenas = 8,
    [int]$Seed = 41,
    # Genomas campeones (Genomes/<Nombre>.json junto al ejecutable) con los que arranca una corrida nueva.
    [string[]]$SeedGenomes = @(),
    # Cuatro roles rivales (p. ej. brawler:3,model:OZY_NN,...); vacío usa chase, edge, random y passive.
    [string[]]$Rivals = @(),
    # Física completa de pelea, la misma que al jugar.
    [switch]$Brawl,
    # Al cargar a un rival con las dos manos, el genético usa la rutina de cargar y lanzar de la CPU difícil.
    [switch]$CpuToss,
    # El último de los cuatro rivales (uno caro, como V5) solo aparece en su duelo y en un trío.
    [switch]$SparseLast,
    [switch]$Pause
)

$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$results = Join-Path $root 'results'
$run = Join-Path $results $RunId

if ($Pause) {
    if (-not (Test-Path $run)) { Write-Error "No existe la corrida $RunId."; exit 1 }
    Set-Content -Path (Join-Path $run 'PAUSE') -Value '' -Encoding utf8
    Write-Host "Pausa pedida: la corrida $RunId se detendrá al terminar la generación en curso."
    exit 0
}

$exe = Join-Path $root 'builds\Windows-training\GangFight.exe'
if (-not (Test-Path $exe)) { Write-Error "Falta el jugador $exe. Compílalo con GangFight > Compilar > Windows para entrenamiento."; exit 1 }

New-Item -ItemType Directory -Force -Path $run | Out-Null
$config = Join-Path $run 'config.json'
$resume = Test-Path $config
if ($resume) {
    # Al retomar, población, rondas, generaciones y semilla salen de config.json salvo que se indiquen explícitamente.
    $saved = Get-Content $config -Raw | ConvertFrom-Json
    if (-not $PSBoundParameters.ContainsKey('Population')) { $Population = $saved.population }
    if (-not $PSBoundParameters.ContainsKey('Rounds')) { $Rounds = $saved.rounds }
    if (-not $PSBoundParameters.ContainsKey('Generations')) { $Generations = $saved.max_generations }
    if (-not $PSBoundParameters.ContainsKey('Seed')) { $Seed = $saved.seed }
    if (-not $PSBoundParameters.ContainsKey('Rivals') -and $saved.rivals) { $Rivals = @($saved.rivals) }
    if (-not $PSBoundParameters.ContainsKey('Brawl') -and $saved.brawl) { $Brawl = [switch]$true }
    if (-not $PSBoundParameters.ContainsKey('SparseLast') -and $saved.sparse_last) { $SparseLast = [switch]$true }
    if ($SeedGenomes.Count -gt 0) { Write-Warning "-SeedGenomes solo aplica al iniciar una corrida; se ignora al retomar." }
    Write-Host "Retomando $RunId (población $Population, rondas $Rounds, $Generations generaciones, semilla $Seed)..."
} else {
    Write-Host "Iniciando $RunId..."
}

# Evita que Windows se suspenda por inactividad mientras corre (no evita la suspensión al cerrar la tapa).
Add-Type -Namespace GangFight -Name Power -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("kernel32.dll")]
public static extern uint SetThreadExecutionState(uint flags);
'@
[GangFight.Power]::SetThreadExecutionState([uint32]'0x80000001') | Out-Null
$csv = Join-Path $run 'generations.csv'
$maxRestarts = 3
try {
    for ($attempt = 0; ; $attempt++) {
        $log = Join-Path $run ("player-" + (Get-Date -Format 'yyyyMMdd-HHmmss') + ".log")
        $arguments = @('-batchmode', '-nographics', '-logFile', "`"$log`"", '--gf-mode', 'evolve', '--gf-run-id', $RunId,
            '--gf-results', "`"$results`"", '--gf-population', $Population, '--gf-rounds', $Rounds,
            '--gf-generations', $Generations, '--gf-arenas', $Arenas, '--gf-seed', $Seed)
        if ($resume) { $arguments += '--gf-resume' }
        elseif ($SeedGenomes.Count -gt 0) { $arguments += @('--gf-seed-genomes', ($SeedGenomes -join ',')) }
        if ($Rivals.Count -gt 0) { $arguments += @('--gf-rivals', "`"$($Rivals -join ',')`"") }
        if ($Brawl) { $arguments += '--gf-brawl' }
        if ($CpuToss -and -not $resume) { $arguments += '--gf-cpu-toss' }
        if ($SparseLast) { $arguments += '--gf-sparse-last' }
        $process = Start-Process -FilePath $exe -ArgumentList $arguments -PassThru -NoNewWindow
        $null = $process.Handle  # conserva el handle para leer ExitCode al terminar
        while (-not $process.HasExited) {
            Start-Sleep -Seconds 30
            if (Test-Path $csv) {
                $last = Get-Content $csv -Tail 1
                if ($last -notlike 'generation,*') {
                    $cols = $last.Split(',')
                    Write-Host ("{0:HH:mm}  generación {1}  fase {2}  mejor {3}  media {4}  tiempo agotado {5}" -f (Get-Date), $cols[0], $cols[1], $cols[2], $cols[3], $cols[5])
                }
            }
        }
        $code = $process.ExitCode
        Write-Host "El jugador terminó con código $code. Registro: $log"
        $resume = Test-Path $config
        if ($code -eq 0 -or -not $resume -or $attempt -ge $maxRestarts) { exit $code }
        Write-Host "Reintentando desde la última generación guardada ($($attempt + 1)/$maxRestarts)..."
        Start-Sleep -Seconds 10
    }
} finally {
    [GangFight.Power]::SetThreadExecutionState([uint32]'0x80000000') | Out-Null
}
