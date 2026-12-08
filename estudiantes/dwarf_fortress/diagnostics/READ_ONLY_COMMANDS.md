# Reproducible Windows read-only Lua probes

Run from the installation directory with `DF_ROOT` set. These commands do not unpause or mutate. DFHack prints JSON across multiple lines; a zero exit code does not rule out a Lua traceback.

```powershell
Set-Location -LiteralPath $env:DF_ROOT
$code='local s={world=dfhack.isWorldLoaded(),map=dfhack.isMapLoaded(),fort=dfhack.world.isFortressMode(),paused=dfhack.world.ReadPauseState(),year=df.global.cur_year,year_tick=df.global.cur_year_tick,frame=df.global.world.frame_counter,citizens=#dfhack.units.getCitizens(),orders=#df.global.world.manager_orders.all};print(require[[json]].encode(s))'
& .\hack\dfhack-run.exe lua $code
```

```powershell
$code='local s={buildings={},orders={}};for _,b in ipairs(df.global.world.buildings.all) do local t=df.building_type[b:getType()];local k=t;if t==[[Workshop]] then k=k..[[/]]..tostring(df.workshop_type[b.type]) end;local x=s.buildings[k] or {total=0,complete=0};x.total=x.total+1;if b:getBuildStage()==b:getMaxBuildStage() then x.complete=x.complete+1 end;s.buildings[k]=x end;for _,o in ipairs(df.global.world.manager_orders.all) do table.insert(s.orders,{job=df.job_type[o.job_type],reaction=o.reaction_name,left=o.amount_left,total=o.amount_total}) end;print(require[[json]].encode(s))'
& .\hack\dfhack-run.exe lua $code
```

```powershell
$code='local s={};for _,i in ipairs(df.global.world.items.all) do local t=df.item_type[i:getType()];if t==[[DRINK]] or t==[[PLANT]] or t==[[SEEDS]] or t==[[BARREL]] or t==[[WOOD]] or t==[[FOOD]] or t==[[TOOL]] then local token=dfhack.matinfo.decode(i);local m=token and token:getToken() or [[NONE]];local k=t..[[|]]..m..[[|]]..tostring(i:getSubtype());local x=s[k] or {stacks=0,units=0,forbid=0,in_job=0,rotten=0};x.stacks=x.stacks+1;x.units=x.units+i:getStackSize();if i.flags.forbid then x.forbid=x.forbid+i:getStackSize() end;if i.flags.in_job then x.in_job=x.in_job+i:getStackSize() end;if i.flags.rotten then x.rotten=x.rotten+i:getStackSize() end;s[k]=x end end;print(require[[json]].encode(s))'
& .\hack\dfhack-run.exe lua $code
```

```powershell
$code='local s={barrels={empty=0,occupied=0,content_types={}},tools={}};for _,i in ipairs(df.global.world.items.all) do local t=df.item_type[i:getType()];if t==[[BARREL]] or t==[[TOOL]] then local c=dfhack.items.getContainedItems(i);local n=#c;local x=t==[[BARREL]] and s.barrels or s.tools;if t==[[BARREL]] then if n==0 then x.empty=x.empty+1 else x.occupied=x.occupied+1 end;for _,v in ipairs(c) do local k=df.item_type[v:getType()];x.content_types[k]=(x.content_types[k] or 0)+v:getStackSize() end else local d=df.global.world.raws.itemdefs.tools[i:getSubtype()];table.insert(x,{subtype=i:getSubtype(),id=d and d.id or [[UNKNOWN]],contents=n}) end end end;print(require[[json]].encode(s))'
& .\hack\dfhack-run.exe lua $code
```

The container command with subtype IDs was executed in two read-only steps; the combined form above has **not** been run and is labeled unverified. Avoid passing literal double quotes inside the Lua command through PowerShell; `require[[json]]` was verified to preserve the module name.
