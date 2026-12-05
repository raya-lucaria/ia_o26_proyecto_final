param(
    [ValidateRange(1, 10000)][int]$Ticks,
    [ValidateRange(5, 600)][int]$WallTimeoutSeconds = 240,
    [string]$DfRoot = $env:DF_ROOT,
    [string]$ExpectedSave = 'test1'
)

$ErrorActionPreference = 'Stop'
if (-not $DfRoot) { throw 'DF_ROOT is required' }
$client = Join-Path $DfRoot 'hack/dfhack-run.exe'
if (-not (Test-Path -LiteralPath $client)) { throw "DFHack client missing: $client" }

function Invoke-DfLua([string]$Code) {
    $output = & $client lua $Code 2>&1 | Out-String
    if ($LASTEXITCODE -ne 0 -or $output -match 'stack traceback:|\(lua command\):') {
        throw "DFHack Lua failed: $output"
    }
    return $output
}

function Get-State {
    $code = 'print(require[[json]].encode({world=dfhack.isWorldLoaded(),map=dfhack.isMapLoaded(),fort=dfhack.world.isFortressMode(),paused=dfhack.world.ReadPauseState(),save=df.global.world.cur_savegame.save_dir,year=df.global.cur_year,tick=df.global.cur_year_tick,frame=df.global.world.frame_counter}))'
    return (Invoke-DfLua $code | ConvertFrom-Json)
}

$before = Get-State
if (-not ($before.world -and $before.map -and $before.fort -and $before.paused)) {
    throw 'A loaded, paused Fortress Mode game is required'
}
if ($before.save -ne $ExpectedSave) { throw "Unexpected save: $($before.save)" }

try {
    Invoke-DfLua "dfhack.timeout($Ticks,[[ticks]],function() dfhack.world.SetPauseState(true) end);dfhack.world.SetPauseState(false)" | Out-Null
    $deadline = (Get-Date).AddSeconds($WallTimeoutSeconds)
    do {
        Start-Sleep -Seconds 2
        $after = Get-State
        if ($after.paused) { break }
    } while ((Get-Date) -lt $deadline)
    if (-not $after.paused) { throw "Wall timeout after $WallTimeoutSeconds seconds" }
    $advanced = (($after.year - $before.year) * 403200) + $after.tick - $before.tick
    if ($advanced -lt $Ticks -or $advanced -gt ($Ticks + 2)) {
        throw "Tick bound mismatch: requested $Ticks, advanced $advanced"
    }
    [pscustomobject]@{requested=$Ticks; advanced=$advanced; before=$before; after=$after} |
        ConvertTo-Json -Depth 5
}
finally {
    $state = Get-State
    if (-not $state.paused) { Invoke-DfLua 'dfhack.world.SetPauseState(true)' | Out-Null }
}
