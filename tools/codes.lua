local mt=emu.memType
local f=assert(io.open(OUT.."/memory.bin","wb"))
local frame=0
local sequence={"up","up","down","down","left","right","left","right","b","a"}
local firsthit=nil
if MATCHER then emu.addMemoryCallback(function() if not firsthit then firsthit=frame end end,emu.callbackType.exec,MATCHER,MATCHER,emu.cpuType.nes) end
emu.addEventCallback(function()
 local keys={up=false,down=false,left=false,right=false,a=false,b=false,start=false,select=false}
 local begin
 if FAMILY=="gradius" or FAMILY=="gradius2" then
   keys.start=frame==145 or frame==320 or frame==534
   begin=382
 else
   begin=firsthit and firsthit+4 or 3000
   keys.start=frame==145 or frame==320 or frame==465 or frame==begin+76
 end
 if CODE and frame>=begin and frame<begin+60 and (frame-begin)%6<2 then keys[sequence[1+math.floor((frame-begin)/6)]]=true end
 emu.setInput(keys,0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if frame%4==0 then
   local b={}
   for n=0,2047 do b[n+1]=string.char(emu.read(n,mt.nesInternalRam)&255) end
   f:write(string.pack("<I4",frame),table.concat(b))
 end
 if frame==1024 then f:close();local t=assert(io.open(OUT.."/matcher.txt","w"));t:write(tostring(firsthit));t:close();emu.stop(0) end
end,emu.eventType.endFrame)
