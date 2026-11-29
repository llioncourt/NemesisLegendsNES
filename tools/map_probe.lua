-- Rastreamento do leitor de cenário. Mantém a localização física de cada acesso ao PRG.
local mt=emu.memType
local cpu=emu.cpuType.nes
local rd=emu.callbackType.read
local wr=emu.callbackType.write
local ex=emu.callbackType.exec
local frame=0
local prior=0
local active=false
local refs={}
local pc=0
local phys=0
local out=assert(io.open(OUT.."/bus.bin","wb"))
local buffer={}
local function flush()
 if #buffer>0 then out:write(table.concat(buffer));buffer={} end
end
local function map(a)
 if a<32768 then return 255 end
 local c=emu.convertAddress(a,mt.nesMemory)
 return c and c.address and c.address//8192 or 255
end
local function store(op,addr,value)
 buffer[#buffer+1]=string.pack("<I2BI2BI2BB",frame,op,pc,phys,addr,map(addr),value&255)
 if #buffer>=8192 then flush() end
end
local function attach()
 refs[1]=emu.addMemoryCallback(function(a,v) pc=a;phys=map(a) end,ex,0x8000,0xffff,cpu)
 refs[2]=emu.addMemoryCallback(function(a,v) if a<pc or a>pc+2 then store(0,a,v) end end,rd,0x8000,0xffff,cpu)
 refs[3]=emu.addMemoryCallback(function(a,v) store(1,a,v) end,wr,0,0x7ff,cpu)
 refs[4]=emu.addMemoryCallback(function(a,v) store(2,a,v) end,wr,0x2000,0x2007,cpu)
end
local function detach()
 emu.removeMemoryCallback(refs[1],ex,0x8000,0xffff,cpu);emu.removeMemoryCallback(refs[2],rd,0x8000,0xffff,cpu)
 emu.removeMemoryCallback(refs[3],wr,0,0x7ff,cpu);emu.removeMemoryCallback(refs[4],wr,0x2000,0x2007,cpu)
 flush()
end
emu.addEventCallback(function()
 emu.setInput({start=(frame==145 or frame==320 or frame==465),a=frame>330 and frame%6<3,b=frame>330 and frame%8<4},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if frame>96 and frame<=530 then for _,address in ipairs(SELECTORS) do emu.write(address,SLOT,mt.nesInternalRam) end end
 if frame>330 then emu.write(GUARD,GUARDVAL,mt.nesInternalRam) end
 local wanted=false
 for _,pair in ipairs(WINDOWS) do if frame>=pair[1] and frame<=pair[2] then wanted=true end end
 if wanted~=active then if wanted then attach() else detach() end end
 active=wanted
 if frame>WINDOWS[#WINDOWS][2]+1 then out:close();emu.stop(0) end
end,emu.eventType.endFrame)
