param(
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$Level,
    [Parameter(Mandatory=$true)][ValidatePattern('^[a-zA-Z0-9_-]+$')][string]$SourceId,
    [ValidateRange(1,1000)][int]$Episodes=5,
    [ValidateRange(1,1440)][int]$Minutes=30
)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$models = Join-Path $PSScriptRoot 'modelos'
$logs = Join-Path $PSScriptRoot 'datos\logs'
$source = Join-Path $models $SourceId
foreach ($p in @($python,'eval_adaptive_v4.py',"${source}.pt","${source}.ship.pt")) {
    if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { throw "Missing: $p" }
}
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$run = [guid]::NewGuid().ToString('N').Substring(0,12)
$output = Join-Path $logs "eval_${Level}_$run.csv"
$cli = @('-u','eval_adaptive_v4.py','--cube',"${source}.pt",'--ship',"${source}.ship.pt",'--episodes',$Episodes,'--minutes',$Minutes,'--max-steps',30000,'--output',$output)
if (Test-Path -LiteralPath "${source}.mechanics.pt") { $cli += @('--mechanics',"${source}.mechanics.pt") }
# Do not silently add a specialist not present in the checkpoint under evaluation.
Write-Host "OUTPUT=$output"
$ErrorActionPreference = 'Continue'
& $python @cli
$code = $LASTEXITCODE
if (Test-Path -LiteralPath $output) {
    Import-Csv $output | Group-Object policy | ForEach-Object {
        $stats = $_.Group | Measure-Object -Property percent -Average -Maximum -Minimum
        [PSCustomObject]@{ Policy=$_.Name; Attempts=$_.Count; Wins=@($_.Group | Where-Object {$_.outcome -eq 'WIN'}).Count; Average=[math]::Round($stats.Average,2); Best=[math]::Round($stats.Maximum,2); Worst=[math]::Round($stats.Minimum,2) }
    } | Format-Table
}
exit $code
