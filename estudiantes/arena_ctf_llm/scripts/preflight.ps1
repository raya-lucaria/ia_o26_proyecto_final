$ErrorActionPreference = 'Stop'
docker version --format 'Docker Engine {{.Server.Version}}'
if ($LASTEXITCODE -ne 0) { throw 'FALLA: motor Docker inaccesible' }
docker compose version
if ($LASTEXITCODE -ne 0) { throw 'FALLA: Compose inaccesible' }
nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv
if ($LASTEXITCODE -ne 0) { throw 'FALLA: nvidia-smi no respondió' }
$hostInfo = Get-CimInstance Win32_ComputerSystem
"RAM total (GiB): {0:N1}" -f ($hostInfo.TotalPhysicalMemory / 1GB)
$disco = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'"
"Disco libre (GiB): {0:N1}" -f ($disco.FreeSpace / 1GB)
if (Get-Command tailscale -ErrorAction SilentlyContinue) { 'Tailscale instalado' } else { 'Tailscale no disponible en PATH' }
if (!(Test-Path .env)) { throw 'FALLA: falta .env' }
'Configuración .env presente'
