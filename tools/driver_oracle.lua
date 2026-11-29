local started=false
local ticks=-1
local f=assert(io.open(TRACE,"wb"))
local seen=0
emu.addMemoryCallback(function() if not started then started=true end end,emu.callbackType.exec,INIT,INIT,emu.cpuType.nes)
emu.addMemoryCallback(function()
 if not started then return end
 ticks=ticks+1
 if ticks>=LIMIT then f:close();emu.stop(0);return end
end,emu.callbackType.exec,PLAY,PLAY,emu.cpuType.nes)
emu.addMemoryCallback(function(addr,v)
 if started and ticks<LIMIT and addr~=0x4014 and addr~=0x4016 then
  f:write(string.pack("<i4I2B",ticks,addr,v&255))
 end
end,emu.callbackType.write,0x4000,0x4017,emu.cpuType.nes)
emu.addEventCallback(function()
 seen=seen+1;if seen>LIMIT+550 then f:close();emu.stop(started and 3 or 4) end
end,emu.eventType.endFrame)
