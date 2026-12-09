$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Create .venv first.' }
& $python -c "import torch, numpy, gymnasium; print('torch',torch.__version__); print('numpy',numpy.__version__); print('gymnasium',gymnasium.__version__)"
if ($LASTEXITCODE -ne 0) { throw 'Dependency import failed.' }
& $python train_live_adaptive_v42.py --help
if ($LASTEXITCODE -ne 0) { throw 'Trainer import failed.' }
& $python eval_adaptive_v4.py --help
if ($LASTEXITCODE -ne 0) { throw 'Evaluator import failed.' }
& $python -m unittest discover -p 'test_gd*.py' -v
if ($LASTEXITCODE -ne 0) { throw 'Unit tests failed.' }
& $python test_adaptive_v4.py
if ($LASTEXITCODE -ne 0) { throw 'Adaptive V4 tests failed.' }
Write-Host 'Offline checks passed. This does not test the live Geometry Dash bridge.'
