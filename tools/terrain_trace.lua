-- Registra o endereço indexado pelo 6502. Os controles de cenário escrevem apenas na RAM.
local mt = emu.memType
local cpu = emu.cpuType.nes
local frame, raster = 0, nil
local orderFile = assert(io.open(OUT.."/order.tsv","w"))
local profileFile = assert(io.open(OUT.."/profiles.tsv","w"))
local movement = assert(io.open(OUT.."/scroll.bin","wb"))
local profiles = {}
local lastPage, lastAxis, lastStage
local function rd(addr) return emu.read(addr, mt.nesInternalRam)&255 end
local function rb(addr) return emu.read(addr, mt.nesDebug)&255 end
local function mapped(addr, typ)
 local c = emu.convertAddress(addr, typ)
 return c and c.address or -1
end
local function block(addr, n)
 local t = {}
 for i=0,n-1 do t[i+1] = string.char(emu.read(addr+i, mt.nesPpuDebug)&255) end
 return table.concat(t)
end
orderFile:write("frame\tstage\tpage\tvalue\torder_cpu\tprg_offset\tmode\tpage_counter\treader_cpu\n")
profileFile:write("frame\tstage\tpage\tscanline\tbg_pattern\tprofile\tphysical_chr_1k\tthreshold_a\tthreshold_b\n")
emu.addMemoryCallback(function()
 local counter, stage = rd(PAGE), rd(SELECTOR)
 local page = emu.getState()["cpu.y"]
 local ptr = rd(ORDERZP) + 256*rd(ORDERZP+1)
 if ptr<0x8000 or ptr+page>=0xc000 then return end
 local key=page*256+counter
 if key==lastPage and stage==lastStage and ptr==lastAxis then return end
 lastPage,lastStage,lastAxis=key,stage,ptr
 local addr=ptr+page
 orderFile:write(table.concat({frame,stage,page,rb(addr),ptr,mapped(addr,mt.nesMemory),rd(MODE),counter,READER},"\t").."\n")
end,emu.callbackType.exec,READER,READER,cpu)
local function sample()
 local state=emu.getState()
 local sl=state["ppu.scanline"] or -1
 if sl<80 or sl>159 then return false end
 local addr=state["ppu.control.backgroundPatternAddr"]
 local pat=block(addr,4096)
 local pal=block(0x3f00,16)
 local key=pat..pal
 local id=profiles[key]
 if id==nil then
  id=#profiles+1
  profiles[id]=key
  profiles[key]=id
  local f=assert(io.open(OUT.."/profile-"..id..".bin","wb"));f:write(key);f:close()
 end
 local banks={}
 for k=0,3 do banks[#banks+1]=mapped(addr+k*1024,mt.nesPpuMemory) end
 profileFile:write(table.concat({frame,rd(SELECTOR),rd(PAGE),sl,addr,id,table.concat(banks,","),rd(THLO),rd(THHI)},"\t").."\n")
 return true
end
emu.addEventCallback(function()
 emu.setInput({start=(frame==145 or frame==320 or frame==465),a=frame>330 and frame%6<3,b=frame>330 and frame%8<4},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if frame>96 and frame<=530 then
  emu.write(SELECTOR,SLOT,mt.nesInternalRam)
  if G2 then emu.write(0x50,SLOT,mt.nesInternalRam) end
 end
 if frame>330 then emu.write(GUARD,G2 and 1 or 90,mt.nesInternalRam) end
 movement:write(string.pack("<BBBBBBBB",rd(SELECTOR),rd(PAGE),rd(SUB),rd(0xfd),rd(0xfc),rd(MODE),rd(THLO),rd(THHI)))
 if raster then
  emu.removeMemoryCallback(raster,emu.callbackType.read,0x2000,0x2fff,cpu,mt.nesPpuMemory)
  raster=nil
 end
 if frame>=550 and frame%96==0 and rd(SELECTOR)==SLOT then
  local calls,done=0,false
  raster=emu.addMemoryCallback(function()
   if done then return end
   calls=calls+1
   if calls%96==0 then done=sample() end
  end,emu.callbackType.read,0x2000,0x2fff,cpu,mt.nesPpuMemory)
 end
 if frame>=LIMIT then
  orderFile:close();profileFile:close();movement:close();emu.stop(0)
 end
end,emu.eventType.endFrame)
