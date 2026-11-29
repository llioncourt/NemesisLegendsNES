local ticks,active=-1,false
local trace=assert(io.open(OUT,"wb"))
local function hook(pc,fn)
 emu.addMemoryCallback(fn,emu.callbackType.exec,pc,pc,emu.cpuType.nes)
end
hook(INIT_CALL,function() active=true end)
hook(PLAY_CALL,function()
 ticks=ticks+1
 if ticks>=LIMIT then trace:close();emu.stop(0);return end
 active=true
end)
hook(PLAY_CALL+3,function() active=false end)
emu.addMemoryCallback(function(addr,v)
 if active and ticks<LIMIT and addr~=0x4014 and addr~=0x4016 then
  trace:write(string.pack("<i4I2B",ticks,addr,v&255))
 end
end,emu.callbackType.write,0x4000,0x4017,emu.cpuType.nes)
local frames=0
emu.addEventCallback(function()
 frames=frames+1
 if frames>LIMIT+550 then trace:close();emu.stop(5) end
end,emu.eventType.endFrame)

