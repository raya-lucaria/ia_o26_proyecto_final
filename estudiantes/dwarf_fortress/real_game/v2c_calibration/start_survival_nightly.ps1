param(
    [switch]$Resume,
    [string]$Output = "real_game/results/v2c_hybrid_survival_nightly",
    [int]$MaxSeconds = 14400
)

$ErrorActionPreference = "Stop"
$teamRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot "../..")).Path
$outputPath = [IO.Path]::GetFullPath((Join-Path $teamRoot $Output))
$resultsRoot = [IO.Path]::GetFullPath((Join-Path $teamRoot "real_game/results"))
if (-not $outputPath.StartsWith($resultsRoot + [IO.Path]::DirectorySeparatorChar)) {
    throw "Output must remain under real_game/results: $outputPath"
}
$checkpoint = Join-Path $outputPath "checkpoint.json"
if ($Resume -and -not (Test-Path -LiteralPath $checkpoint)) {
    throw "Resume requires checkpoint.json: $checkpoint"
}
if (-not $Resume -and (Test-Path -LiteralPath $checkpoint)) {
    throw "A checkpoint already exists; use -Resume"
}
New-Item -ItemType Directory -Path $outputPath -Force | Out-Null

$stamp = Get-Date -Format "yyyyMMdd_HHmmss"
$suffix = if ($Resume) { "_resume_$stamp" } else { "" }
$stdout = Join-Path $outputPath ("stdout" + $suffix + ".log")
$stderr = Join-Path $outputPath ("stderr" + $suffix + ".log")
$python = (& py -3.12 -c "import sys; print(sys.executable)").Trim()
if (-not $python) { throw "py -3.12 did not return a Python executable" }

$arguments = @(
    "-u", "-B", "-m", "real_game.v2c_calibration.survival_nightly",
    "--max-seconds", "$MaxSeconds", "--output", $Output
)
if ($Resume) { $arguments += "--resume" }
$env:PYTHONPATH = "simulator;."
$env:V2C_SURVIVAL_STDOUT_LOG = $stdout
$env:V2C_SURVIVAL_STDERR_LOG = $stderr
$process = Start-Process -FilePath $python -ArgumentList $arguments `
    -WorkingDirectory $teamRoot -WindowStyle Hidden `
    -RedirectStandardOutput $stdout -RedirectStandardError $stderr -PassThru

Start-Sleep -Seconds 2
if ($process.HasExited -and $process.ExitCode -ne 0) {
    $tail = if (Test-Path -LiteralPath $stderr) { Get-Content -LiteralPath $stderr -Tail 20 } else { @() }
    throw "Evaluation exited with code $($process.ExitCode): $($tail -join [Environment]::NewLine)"
}
[pscustomobject]@{
    PID = $process.Id
    Running = -not $process.HasExited
    Output = $outputPath
    Stdout = $stdout
    Stderr = $stderr
    Resume = [bool]$Resume
}
