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
    $code = 'local f=dfhack.gui.getCurFocus(true);print(require[[json]].encode({world=dfhack.isWorldLoaded(),map=dfhack.isMapLoaded(),fort=dfhack.world.isFortressMode(),paused=dfhack.world.ReadPauseState(),save=df.global.world.cur_savegame.save_dir,year=df.global.cur_year,tick=df.global.cur_year_tick,frame=df.global.world.frame_counter,focus=table.concat(f,[[/]])}))'
    return (Invoke-DfLua $code | ConvertFrom-Json)
}

function Ensure-AdvanceableScreen($state) {
    if ($state.focus -eq 'dwarfmode/Options') {
        # The native Save/Quit menu keeps the simulation paused even when
        # df.global.pause_state is cleared. Send the real LEAVESCREEN event
        # through DFHack instead of relying on OS-level keystrokes.
        Invoke-DfLua "local gui=require[[gui]];gui.simulateInput(dfhack.gui.getCurViewscreen(),[[LEAVESCREEN]])" | Out-Null
        Start-Sleep -Milliseconds 250
        $state = Get-State
    }
    if ($state.focus -match 'dwarfmode/Options') {
        throw 'Game is in the native Save/Quit menu; could not return to dwarfmode'
    }
    return $state
}

$before = Get-State
if (-not ($before.world -and $before.map -and $before.fort -and $before.paused)) {
    throw 'A loaded, paused Fortress Mode game is required'
}
if ($before.save -ne $ExpectedSave) { throw "Unexpected save: $($before.save)" }
$before = Ensure-AdvanceableScreen $before

$game = @(Get-CimInstance Win32_Process -Filter "Name = 'Dwarf Fortress.exe'")
if ($game.Count -ne 1 -or $game[0].ExecutablePath -ne (Join-Path $DfRoot 'Dwarf Fortress.exe')) {
    throw 'Expected exactly one Dwarf Fortress instance from DF_ROOT'
}
(New-Object -ComObject WScript.Shell).AppActivate([int]$game[0].ProcessId) | Out-Null

try {
    $armed = Invoke-DfLua "local id=dfhack.timeout($Ticks,[[ticks]],function() df.global.pause_state=true end);df.global.pause_state=false;print(require[[json]].encode({id=id}))" | ConvertFrom-Json
    if (-not $armed.id) { throw 'Could not arm in-game pause timer' }
    $timerId = [int]$armed.id
    $deadline = (Get-Date).AddSeconds($WallTimeoutSeconds)
    $started = $false
    do {
        Start-Sleep -Milliseconds 500
        $after = Get-State
        $after = Ensure-AdvanceableScreen $after
        if (-not $after.paused -or $after.year -ne $before.year -or $after.tick -ne $before.tick) {
            $started = $true
        }
        $advanced = (($after.year - $before.year) * 403200) + $after.tick - $before.tick
        if ($started -and $after.paused) {
            if ($advanced -lt $Ticks) { throw "Game paused early after $advanced of $Ticks ticks" }
            break
        }
        if ($advanced -ge $Ticks) {
            Invoke-DfLua 'df.global.pause_state=true' | Out-Null
            $after = Get-State
            break
        }
    } while ((Get-Date) -lt $deadline)
    if (-not $started) { throw 'Game did not unpause or advance within wall timeout' }
    if (-not $after.paused) { throw "Wall timeout after $WallTimeoutSeconds seconds" }
    $advanced = (($after.year - $before.year) * 403200) + $after.tick - $before.tick
    if ($advanced -lt $Ticks -or $advanced -gt ($Ticks + 2)) {
        throw "Tick bound mismatch: requested $Ticks, advanced $advanced"
    }
    [pscustomobject]@{requested=$Ticks; advanced=$advanced; before=$before; after=$after} |
        ConvertTo-Json -Depth 5
}
finally {
    try {
        if ($timerId) { Invoke-DfLua "dfhack.timeout_active($timerId,nil)" | Out-Null }
    } finally {
        Invoke-DfLua 'df.global.pause_state=true' | Out-Null
        Start-Sleep -Milliseconds 500
        $state = Get-State
        if (-not $state.paused) { throw 'Unable to verify stable game pause' }
    }
}
