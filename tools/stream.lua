local mt=emu.memType
local frame=0
local f=assert(io.open(OUT.."/video.wire","wb"))
local a=assert(io.open(OUT.."/apu.bin","wb"))
local function rd(i) return emu.read(i,mt.nesInternalRam) & 255 end
local function mem(addr,n,typ)
  local t={}
  for j=0,n-1 do t[j+1]=string.char(emu.read(addr+j,typ)&255) end
  return table.concat(t)
end
local sc={}
emu.addMemoryCallback(function(addr,value)
 a:write(string.pack("<I4I2B",frame,addr,value&255))
end,emu.callbackType.write,0x4000,0x4017,emu.cpuType.nes)
emu.addMemoryCallback(function(addr,v)
 if #sc<24 then sc[#sc+1]=v&255 end
end,emu.callbackType.write,0x2005,0x2005,emu.cpuType.nes)
emu.addEventCallback(function()
 emu.setInput({start=(frame==145 or frame==320 or frame==465),a=frame>330 and frame%6<3,b=frame>330 and frame%8<4},0)
end,emu.eventType.inputPolled)
local counter=assert(io.open(OUT.."/camera.bin","wb"))
emu.addEventCallback(function()
 frame=frame+1
 if frame>96 and frame<=530 then
  for _,address in ipairs(SELECTORS) do emu.write(address,SLOT,mt.nesInternalRam) end
 end
 if frame>330 then emu.write(GUARD,GUARDVAL,mt.nesInternalRam) end
 local sx,sy,stage=rd(0xfd),rd(0xfc),rd(SELECTORS[1])
 counter:write(string.pack("<I4BBBB",frame,sx,sy,stage,#sc))
 if #sc>0 then counter:write(string.char(table.unpack(sc))) end
 if frame>=512 and frame%64==0 then
   local png=emu.takeScreenshot()
   local ram=mem(0,2048,mt.nesInternalRam)
   local video=mem(0,16384,mt.nesPpuDebug)
   local oam=mem(0,256,mt.nesSpriteRam)
   local state=emu.getState()
   local bank=state["ppu.control.backgroundPatternAddr"] or 0
   f:write(string.pack("<I4BBBI2I4",frame,sx,sy,stage,bank,#png),ram,video,oam,png)
 end
 sc={}
 if frame>=LIMIT then
   f:close();a:close();counter:close()
   local marker=assert(io.open(OUT.."/frames.txt","w"));marker:write(tostring(frame));marker:close();emu.stop(0)
 end
end,emu.eventType.endFrame)
