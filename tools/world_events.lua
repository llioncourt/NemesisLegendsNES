local mt,cpu=emu.memType,emu.cpuType.nes
local nr,frame=0,0
local out=assert(io.open(OUT.."/events.tsv","w"))
local actor=assert(io.open(OUT.."/actors.bin","wb"))
local history,lastTrigger,lastStage={},nil,nil
local function rd(a) return emu.read(a,mt.nesInternalRam)&255 end
local function word(a) return rd(a)+256*rd(a+1) end
local function phys(a)
 if a<0x8000 then return -1 end
 local q=emu.convertAddress(a,mt.nesMemory)
 return q and q.address or -1
end
local function emit(kind,page,cursor,addr,pc)
 out:write(table.concat({frame,rd(SELECTOR),kind,page,cursor,addr,phys(addr),pc,phys(pc)},"\t").."\n")
end
out:write("frame\tstage\tkind\tpage\tindex\tcpu\tprg\treader\treader_prg\n")
emu.addMemoryCallback(function()
 local page,cursor=rd(SPAWNPAGE),rd(CURSOR)
 local ptr=word(10)
 emit("wave",page,cursor,ptr+cursor,SPAWN)
end,emu.callbackType.exec,SPAWN,SPAWN,cpu)
for _,candidate in ipairs(CONDITIONS) do
 local pc,bank,tableaddr,pos=candidate[1],candidate[2],candidate[3],candidate[4]
 emu.addMemoryCallback(function()
  if phys(pc)//8192~=bank then return end
  local idx=rd(pos)
  local key=pc*65536+rd(SELECTOR)*256+idx
  if key==lastTrigger then return end
  lastTrigger=key
  emit("threshold",rd(SPAWNPAGE),idx,tableaddr+2*idx,pc)
 end,emu.callbackType.exec,pc,pc,cpu)
end
emu.addMemoryCallback(function()
 if G2 and phys(DISPATCH)//8192~=3 then return end
 local slot=rd(0x10)
 if slot>=SLOTS or rd(SELECTOR)~=SLOT then return end
 local state,typ,target=rd(ACTIVE+slot),rd(TYPE+slot),word(4)
 local signature=(target*256+typ)*256+state
 if history[slot]==signature and frame%4~=0 then return end
 history[slot]=signature
 local bank=phys(target)
 actor:write(string.pack("<I2BBBBBBI2B",frame,slot,typ,state,rd(XPOS+slot),rd(YPOS+slot),rd(VISUAL+slot),target,bank<0 and 255 or bank//8192))
end,emu.callbackType.exec,DISPATCH,DISPATCH,cpu)
emu.addEventCallback(function()
 local playing=frame>750
 -- Varre as duas direções durante combate para atingir alvos fora da linha inicial.
 local vertical=not G2 and SLOT%2==1
 local cycle=frame%192
 emu.setInput({start=(frame==145 or frame==320 or frame==465),a=frame>330 and frame%6<3,b=frame>330 and frame%8<4,
    up=playing and not vertical and cycle<60,down=playing and not vertical and cycle>=96 and cycle<156,
    left=playing and vertical and cycle<60,right=playing and vertical and cycle>=96 and cycle<156},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if frame>96 and frame<=530 then
  emu.write(SELECTOR,SLOT,mt.nesInternalRam)
  if G2 then emu.write(0x50,SLOT,mt.nesInternalRam) end
 end
 if frame>330 then emu.write(GUARD,G2 and 1 or 90,mt.nesInternalRam) end
 local s=rd(SELECTOR)
 if s~=lastStage then emit("stage",rd(SPAWNPAGE),s,0,0);lastStage=s end
 if frame>=LIMIT then
  local cdl=emu.getCdlData(mt.nesPrgRom);local at=cdl[0]~=nil and 0 or 1
  local t={}
  for i=0,emu.getMemorySize(mt.nesPrgRom)-1 do t[i+1]=string.char(cdl[i+at] or 0) end
  local f=assert(io.open(OUT.."/runtime.cdl","wb"));f:write(table.concat(t));f:close();out:close();actor:close();emu.stop(0)
 end
end,emu.eventType.endFrame)
