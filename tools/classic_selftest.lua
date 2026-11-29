local mt=emu.memType
local frame,shown=0,nil
local log=assert(io.open(OUT.."/diagnostico.tsv","w"))
log:write("frame\tkind\tpc\tinput\tcheck_PRG\tcheck_CHR\tresult_PRG\tresult_CHR\tA\tbank\tppu_bank\n")
local function rd(a) return emu.read(a,mt.nesInternalRam)&255 end
local function stamp(event,pc)
 local state=emu.getState()
 local bank=emu.convertAddress(0,mt.nesPpuMemory)
 log:write(table.concat({frame,event,pc,rd(7),rd(0xa8)+256*rd(0xa9),rd(0xaa)+256*rd(0xab),rd(0xa0),rd(0xa2),state["cpu.a"],rd(0x2d),bank and bank.address or -1},"\t").."\n")
end
emu.addEventCallback(function() emu.setInput({a=true,b=true},0) end,emu.eventType.inputPolled)
emu.addMemoryCallback(function() stamp("controle",GATE) end,emu.callbackType.exec,GATE,GATE,emu.cpuType.nes)
emu.addMemoryCallback(function()
 stamp("comparacao",VERIFY)
 if ALTER~=0 then
  for i=0,1 do
   local a=0xa8+2*i
   local lo=emu.read(EXPECTED+2*i,mt.nesDebug)&255
   local hi=emu.read(EXPECTED+2*i+1,mt.nesDebug)&255
   local matched=(rd(a)==lo and rd(a+1)==hi)
   emu.write(a,matched and (lo~1) or lo,mt.nesInternalRam)
   emu.write(a+1,hi,mt.nesInternalRam)
  end
  stamp("estimulo",VERIFY)
 end
end,emu.callbackType.exec,VERIFY,VERIFY,emu.cpuType.nes)
emu.addMemoryCallback(function()
 if shown==nil then shown=frame end
 stamp("exibicao",DISPLAY)
end,emu.callbackType.exec,DISPLAY,DISPLAY,emu.cpuType.nes)
local function bytes(first,n,kind)
 local a={};for i=0,n-1 do a[i+1]=string.char(emu.read(first+i,kind)&255) end;return table.concat(a)
end
local function writeout(name,value) local f=assert(io.open(OUT.."/"..name,"wb"));f:write(value);f:close() end
emu.addEventCallback(function()
 frame=frame+1
 if shown and frame>=shown+6 then
  writeout("diagnostico.ppu",bytes(0,16384,mt.nesPpuDebug))
  writeout("diagnostico.ram",bytes(0,2048,mt.nesInternalRam))
  writeout("diagnostico.png",emu.takeScreenshot())
  stamp("captura",DISPLAY);log:close();emu.stop(0)
 elseif frame>=720 then log:close();emu.stop(0) end
end,emu.eventType.endFrame)
