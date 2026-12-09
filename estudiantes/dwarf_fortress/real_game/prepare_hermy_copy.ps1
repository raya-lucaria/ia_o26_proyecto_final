param(
    [string]$SourceName = 'region3',
    [Parameter(Mandatory = $true)][ValidatePattern('^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$')]
    [string]$TargetName
)

$ErrorActionPreference = 'Stop'
$saveRoot = Join-Path $env:APPDATA 'Bay 12 Games\Dwarf Fortress\save'
$source = Join-Path $saveRoot $SourceName
$target = Join-Path $saveRoot $TargetName

if ($SourceName -eq $TargetName) { throw 'Source and target save names must differ' }
if (-not (Test-Path -LiteralPath (Join-Path $source 'world.sav') -PathType Leaf)) {
    throw "Active fortress source save (world.sav) not found: $source"
}
if (Test-Path -LiteralPath $target) { throw "Target already exists: $target" }
$running = @(Get-CimInstance Win32_Process -Filter "Name = 'Dwarf Fortress.exe'")
if ($running.Count -gt 1) { throw 'Multiple Dwarf Fortress instances are running' }
if ($running.Count -eq 1) {
    $gameExe = Join-Path $env:DF_ROOT 'Dwarf Fortress.exe'
    if (-not $env:DF_ROOT -or $running[0].ExecutablePath -ne $gameExe) {
        throw 'Running Dwarf Fortress instance does not match DF_ROOT'
    }
    $client = Join-Path $env:DF_ROOT 'hack\dfhack-run.exe'
    $statusText = & $client lua 'print(require[[json]].encode({world=dfhack.isWorldLoaded(),map=dfhack.isMapLoaded()}))' 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0 -or $statusText -match 'stack traceback:|\(lua command\):') {
        throw 'Could not verify that the game is unloaded'
    }
    $state = $statusText | ConvertFrom-Json
    if ($state.world -ne $false -or $state.map -ne $false) {
        throw 'Unload the fortress to the title screen before copying its save'
    }
}

function Get-FileManifest([string]$directory) {
    $prefix = $directory.TrimEnd('\') + '\'
    @(Get-ChildItem -LiteralPath $directory -Recurse -File | ForEach-Object {
        [pscustomobject]@{
            path = $_.FullName.Substring($prefix.Length)
            sha256 = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash
        }
    } | Sort-Object path)
}

$before = @(Get-FileManifest $source)
Copy-Item -LiteralPath $source -Destination $target -Recurse -ErrorAction Stop
$runningAfter = @(Get-CimInstance Win32_Process -Filter "Name = 'Dwarf Fortress.exe'")
if ($runningAfter.Count -ne $running.Count) {
    throw 'Game process changed while copying. Do not load the copy'
}
if ($runningAfter.Count -eq 1) {
    $statusAfter = & $client lua 'print(require[[json]].encode({world=dfhack.isWorldLoaded(),map=dfhack.isMapLoaded()}))' 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0 -or $statusAfter -match 'stack traceback:|\(lua command\):') {
        throw 'Could not verify unloaded game after copy. Do not load the copy'
    }
    $stateAfter = $statusAfter | ConvertFrom-Json
    if ($stateAfter.world -ne $false -or $stateAfter.map -ne $false) {
        throw 'A world loaded during the copy. Do not load the copy'
    }
}
$afterSource = @(Get-FileManifest $source)
$afterCopy = @(Get-FileManifest $target)
$beforeJson = ConvertTo-Json -InputObject $before -Compress -Depth 3
if ($beforeJson -ne (ConvertTo-Json -InputObject $afterSource -Compress -Depth 3) -or
    $beforeJson -ne (ConvertTo-Json -InputObject $afterCopy -Compress -Depth 3)) {
    throw "Source changed or copied save failed verification. Do not load $target"
}

[pscustomobject]@{
    source = $source
    target = $target
    files_verified = $before.Count
    world_sav_sha256 = ($before | Where-Object path -eq 'world.sav').sha256
} | ConvertTo-Json -Depth 3
