param(
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$Level,
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$SourceId,
    [ValidateRange(1,1440)][int]$Minutes=90,
    [ValidateRange(3,100000)][int]$Attempts=300,
    [ValidateRange(1,10000)][int]$Stall=40,
    [ValidateRange(1,100000)][int]$Span=850,
    [ValidateRange(1,50)][int]$Beam=6,
    [ValidateRange(1,64)][int]$Threads=6,
    [switch]$Resume
)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$models = Join-Path $PSScriptRoot 'modelos'
$logs = Join-Path $PSScriptRoot 'datos\logs'
$source = Join-Path $models $SourceId
$metadata = Join-Path $models 'bc_vertical_5e3654a6f0ef.json'
foreach ($p in @($python,'train_live_adaptive_v42.py',"${source}.pt","${source}.ship.pt",$metadata)) {
    if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { throw "Missing: $p" }
}
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$run = [guid]::NewGuid().ToString('N').Substring(0,12)
$name = "live_v42_${Level}_$run"
$dest = Join-Path $models $name
$log = Join-Path $logs "$name.txt"
$seed = Get-Random -Minimum 10000 -Maximum 999999
$cli = @('-u','train_live_adaptive_v42.py','--cube',"${source}.pt",'--ship',"${source}.ship.pt",'--metadata',$metadata,'--save',"${dest}.pt",'--attempts',$Attempts,'--minutes',$Minutes,'--max-steps',30000,'--span',$Span,'--beam',$Beam,'--stall',$Stall,'--train-every',12,'--replay',24,'--holdout',12,'--epochs',5,'--threads',$Threads,'--no-local','--seed',$seed)
if (Test-Path -LiteralPath "${source}.mechanics.pt") { $cli += @('--initial-mechanics',"${source}.mechanics.pt") }
elseif (Test-Path -LiteralPath (Join-Path $models 'mechanics_46a1e2c65291.pt')) { $cli += @('--mechanics',(Join-Path $models 'mechanics_46a1e2c65291.pt')) }
else { Write-Warning 'No mechanics specialist found; training without it.' }
$banks = @()
foreach ($suffix in @('.npz','.ship.npz','.mechanics.npz','.winning.npz')) {
    if (Test-Path -LiteralPath "${source}${suffix}") { $banks += "${source}${suffix}" }
}
if ($banks.Count -gt 0) { $cli += '--experience'; $cli += $banks }
if ($Resume) {
    $planPath = "${source}.frontier.json"
    if (-not (Test-Path -LiteralPath $planPath)) { throw "Missing: $planPath" }
    $plan = Get-Content -LiteralPath $planPath -Raw | ConvertFrom-Json
    foreach ($key in @('search_model','search_ship','search_mechanics')) {
        if ($plan.$key) {
            $required = Join-Path $models $plan.$key
            if (-not (Test-Path -LiteralPath $required)) { throw "Missing route checkpoint: $required" }
        }
    }
    $cli += @('--resume-plan',$planPath,'--resume-checks',3)
    if (Test-Path -LiteralPath "${source}.memory.jsonl") { $cli += @('--memory',"${source}.memory.jsonl") }
}
Write-Host "LEVEL=$Level SOURCE=$SourceId RESUME=$Resume SEED=$seed BANKS=$($banks.Count)"
Write-Host "OUTPUT_ID=$name"
Write-Host "LOG=$log"
# Native Python uses stderr for some diagnostics; do not terminate the pipe on those.
$ErrorActionPreference = 'Continue'
& $python @cli 2>&1 | Tee-Object -FilePath $log
$code = $LASTEXITCODE
Write-Host "Python exit code: $code | OUTPUT_ID=$name"
exit $code
