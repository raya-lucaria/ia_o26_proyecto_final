param(
    [ValidateSet('all','a','b','c_generate','c_train','final')][string]$Stage = 'final',
    [int]$MaxWallSeconds = 900,
    [int]$SearchSims = 96,
    [int]$MaxMemoryMB = 1024,
    [int]$FinalSeedStart = 3100,
    [int]$FinalSeeds = 4,
    [string]$Artifacts = '',
    [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
if ($MaxWallSeconds -lt 1 -or $SearchSims -lt 1 -or $FinalSeeds -lt 1 -or $MaxMemoryMB -lt 1) { throw 'Limits must be positive' }
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..\..\..')).Path
if ((Split-Path $repo -Leaf) -eq 'neural_mcts') {
    $parent = Split-Path (Split-Path $repo -Parent) -Parent
} else {
    $parent = Split-Path $repo -Parent
}
if (-not $Artifacts) { $Artifacts = Join-Path $parent 'dwarf_research_artifacts' }
$python = Join-Path $env:USERPROFILE 'az_venvs\neural_mcts\Scripts\python.exe'
$controller = Join-Path $PSScriptRoot 'RUN_OVERNIGHT.py'
$arguments = @($controller, '--artifacts', $Artifacts, '--resume',
    '--max-wall-seconds', [string]$MaxWallSeconds, '--search-sims', [string]$SearchSims,
    '--max-memory-mb', [string]$MaxMemoryMB,
    '--final-seed-start', [string]$FinalSeedStart, '--final-seeds', [string]$FinalSeeds)
if ($Stage -ne 'all') { $arguments += @('--only', $Stage) }
if ($DryRun) { $arguments += '--dry-run' }
& $python @arguments
if ($LASTEXITCODE -ne 0) { throw "Controller exited with code $LASTEXITCODE" }
