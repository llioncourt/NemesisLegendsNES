local mt=emu.memType
local cpu=emu.cpuType.nes
local frame,at,restore=0,nil,nil
local locked=false
local function rd(a) return emu.read(a,mt.nesInternalRam)&255 end
local function mem(a,n,kind)
 local t={};for i=0,n-1 do t[i+1]=string.char(emu.read(a+i,kind)&255) end
 return table.concat(t)
end
local wire=assert(io.open(OUT.."/arena.wire","wb"))
local log=assert(io.open(OUT.."/activation.tsv","w"))
log:write("frame\tstage\tpage\tprg\tsuppressed\n")
local function save()
 local state=emu.getState();local png=emu.takeScreenshot()
 wire:write(string.pack("<I4BBBI2I4",frame,rd(0xfd),rd(0xfc),rd(SELECTOR),state["ppu.control.backgroundPatternAddr"],#png),mem(0,2048,mt.nesInternalRam),mem(0,16384,mt.nesPpuDebug),mem(0,256,mt.nesSpriteRam),png)
end
emu.addMemoryCallback(function()
 local addr=rd(10)+256*rd(11)+rd(CURSOR)
 local n=emu.convertAddress(addr,mt.nesMemory)
 locked=(rd(SELECTOR)==SLOT and n and n.address==PRG and rd(WORLD)==CHUNK)
 if locked and not at then at=frame;log:write(table.concat({frame,SLOT,CHUNK,n.address,BLOCK},"\t").."\n");save() end
end,emu.callbackType.exec,TRIGGER,TRIGGER,cpu)
emu.addMemoryCallback(function()
 if locked and BLOCK==1 then
  restore=mem(ACTIVE,17,mt.nesInternalRam)
  for k=0,16 do emu.write(ACTIVE+k,1,mt.nesInternalRam) end
 end
end,emu.callbackType.exec,JSR,JSR,cpu)
emu.addMemoryCallback(function()
 if restore then for k=0,16 do emu.write(ACTIVE+k,string.byte(restore,k+1),mt.nesInternalRam) end;restore=nil end
end,emu.callbackType.exec,JSR+3,JSR+3,cpu)
emu.addMemoryCallback(function() locked=false end,emu.callbackType.exec,EXIT,EXIT,cpu)
CONTROLS
emu.addEventCallback(function()
 frame=frame+1
 if frame>96 and frame<=530 then emu.write(SELECTOR,SLOT,mt.nesInternalRam) end
 if frame>330 then emu.write(GUARD,90,mt.nesInternalRam) end
 if at then
  local d=frame-at
  if d==1 or (d>0 and d<=320 and d%32==0) or (d>320 and d%128==0) then save() end
  if d>=2400 then log:close();wire:close();emu.stop(0) end
 elseif frame>=30000 then log:close();wire:close();emu.stop(3) end
end,emu.eventType.endFrame)
