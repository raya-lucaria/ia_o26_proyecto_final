param(
    [string]$DfRoot = $env:DF_ROOT,
    [string]$EvidencePath = (Join-Path $PSScriptRoot '../results/production-cycle.json')
)

$ErrorActionPreference = 'Stop'
if (-not $DfRoot) { throw 'DF_ROOT is required' }
$client = Join-Path $DfRoot 'hack/dfhack-run.exe'
if (-not (Test-Path -LiteralPath $client)) { throw "DFHack client missing: $client" }
$e = Get-Content -LiteralPath $EvidencePath -Raw | ConvertFrom-Json

function Assert([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}

Assert ($e.barrel.after.barrels - $e.barrel.before.barrels -eq 1) 'Barrel count did not increase by one'
Assert ($e.barrel.after.wood - $e.barrel.before.wood -eq -1) 'Barrel production did not consume one wood item'
Assert ($e.brew.after.plants - $e.brew.before.plants -eq -5) 'Brewing plant change is wrong'
Assert ($e.brew.after.drinks - $e.brew.before.drinks -eq 25) 'Brewing drink change is wrong'
Assert ($e.brew.after.seeds - $e.brew.before.seeds -eq 5) 'Brewing seed change is wrong'
Assert ($e.brew.after.empty_barrels - $e.brew.before.empty_barrels -eq -1) 'Brewing did not fill a barrel'

$code = 'local s={save=df.global.world.cur_savegame.save_dir,fort=dfhack.world.isFortressMode(),paused=dfhack.world.ReadPauseState(),year=df.global.cur_year,tick=df.global.cur_year_tick,wood=0,barrels=0,empty_barrels=0,occupied_barrels=0,plants=0,drinks=0,seeds=0,new_barrel=false,new_barrel_drinks=0,new_drink=false,plant_consumed=true,barrel_job_done=true,brew_job_done=true};for _,i in ipairs(df.global.world.items.all) do local t=df.item_type[i:getType()];if t==[[WOOD]] then s.wood=s.wood+1 elseif t==[[BARREL]] then s.barrels=s.barrels+1;local c=dfhack.items.getContainedItems(i);if #c==0 then s.empty_barrels=s.empty_barrels+1 else s.occupied_barrels=s.occupied_barrels+1 end;if i.id==659 then s.new_barrel=true;for _,v in ipairs(c) do if v:getType()==df.item_type.DRINK then s.new_barrel_drinks=s.new_barrel_drinks+v:getStackSize() end end end elseif t==[[PLANT]] then s.plants=s.plants+i:getStackSize();if i.id==72 then s.plant_consumed=false end elseif t==[[DRINK]] then s.drinks=s.drinks+i:getStackSize();if i.id==662 and i:getStackSize()==25 then s.new_drink=true end elseif t==[[SEEDS]] then s.seeds=s.seeds+i:getStackSize() end end;local j=df.global.world.jobs.list;while j do if j.item then if j.item.id==10 then s.barrel_job_done=false elseif j.item.id==11 then s.brew_job_done=false end end;j=j.next end;print(require[[json]].encode(s))'
$output = & $client lua $code 2>&1 | Out-String
if ($LASTEXITCODE -ne 0 -or $output -match 'stack traceback:|\(lua command\):') { throw "DFHack Lua failed: $output" }
$s = $output | ConvertFrom-Json

Assert ($s.save -eq $e.save -and $s.fort -and $s.paused) 'Unexpected or running fortress'
Assert ($s.year -eq $e.year -and $s.tick -eq $e.brew.after.tick) 'Final tick differs from recorded observation'
Assert ($s.wood -eq $e.barrel.after.wood) 'Wood count differs'
Assert ($s.barrels -eq $e.barrel.after.barrels) 'Barrel count differs'
Assert ($s.empty_barrels -eq $e.brew.after.empty_barrels -and $s.occupied_barrels -eq $e.brew.after.occupied_barrels) 'Barrel occupancy differs'
Assert ($s.plants -eq $e.brew.after.plants -and $s.drinks -eq $e.brew.after.drinks -and $s.seeds -eq $e.brew.after.seeds) 'Brewing inventory differs'
Assert ($s.new_barrel -and $s.new_barrel_drinks -eq $e.brew.after.new_drink_units -and $s.new_drink) 'New barrel/drink items were not observed'
Assert ($s.plant_consumed -and $s.barrel_job_done -and $s.brew_job_done) 'Production inputs or jobs remain'
Write-Output 'PASS: live barrel and brew production cycle'
