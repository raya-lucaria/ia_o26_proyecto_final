$ErrorActionPreference = 'Stop'
$script = Get-Content (Join-Path $PSScriptRoot 'advance.ps1') -Raw
if ($script -notmatch 'dwarfmode/Options') { throw 'advance.ps1 does not detect the native Save/Quit screen' }
if ($script -notmatch 'simulateInput\(dfhack\.gui\.getCurViewscreen\(\),\[\[LEAVESCREEN\]\]\)') {
    throw 'advance.ps1 does not dismiss the native screen through DFHack input'
}
if ($script -notmatch 'could not return to dwarfmode') { throw 'advance.ps1 lacks the menu stall fail-fast guard' }
Write-Output 'advance.ps1 stall regression checks passed'
