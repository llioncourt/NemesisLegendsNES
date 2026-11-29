-- Mesen 2.1.1. Configuração local injetada em um arquivo separado por revisão.
local frame = 0
local mt = emu.memType
local audio = assert(io.open(OUT.."/apu.bin", "wb"))
local mapping = assert(io.open(OUT.."/banks.csv", "w"))
mapping:write("frame,cpu8000,cpuA000,cpuC000,cpuE000,ppu0000,ppu1000\n")
local lastmap = ""
local function store(name, bytes)
  local f = assert(io.open(OUT.."/"..name,"wb")); f:write(bytes); f:close()
end
local function region(addr, length, mem)
  local bytes = {}
  for i=0,length-1 do bytes[i+1]=string.char(emu.read(addr+i,mem)&255) end
  return table.concat(bytes)
end
local function snapshot()
  local prefix=string.format("f%06d",frame)
  store(prefix..".png", emu.takeScreenshot())
  store(prefix..".ppu",region(0,0x4000,mt.nesPpuDebug))
  store(prefix..".oam",region(0,256,mt.nesSpriteRam))
  store(prefix..".ram",region(0,2048,mt.nesInternalRam))
  local f=assert(io.open(OUT.."/"..prefix..".state","w"))
  local state=emu.getState()
  local keys={}
  for k,v in pairs(state) do if type(v)~="table" then keys[#keys+1]=k end end
  table.sort(keys)
  for _,k in ipairs(keys) do f:write(k,"=",tostring(state[k]),"\n") end
  f:close()
end
local function mapped(a,m)
  local ok,x=pcall(emu.convertAddress,a,m)
  if ok and x and x.address then return x.address end
  return -1
end
emu.addMemoryCallback(function(addr,value)
  audio:write(string.pack("<I4I2B",frame,addr,value&255))
end,emu.callbackType.write,0x4000,0x4017,emu.cpuType.nes)
emu.addEventCallback(function()
  local keys={start=(frame==145 or frame==320 or (STAGE_SLOT~=nil and frame==465)),a=frame>330 and frame%6<3,b=frame>330 and frame%8<4}
  emu.setInput(keys,0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
  frame=frame+1
  if STAGE_SLOT~=nil then
    if frame>96 and frame<=530 then
      for _,address in ipairs(STAGE_RAM) do emu.write(address,STAGE_SLOT,mt.nesInternalRam) end
    end
    if GUARD_RAM and frame>330 then emu.write(GUARD_RAM,GUARD_VALUE,mt.nesInternalRam) end
  end
  local m={}
  for _,a in ipairs({0x8000,0xa000,0xc000,0xe000}) do m[#m+1]=mapped(a,mt.nesMemory) end
  for _,a in ipairs({0,0x1000}) do m[#m+1]=mapped(a,mt.nesPpuMemory) end
  local banks=table.concat(m,",")
  if banks~=lastmap then mapping:write(frame,",",banks,"\n");lastmap=banks end
  if frame==1 or frame==120 or frame%120==0 then snapshot() end
  if frame>=FRAMES then
    local cdl=emu.getCdlData(mt.nesPrgRom)
    local bytes={}
    local origin=cdl[0]~=nil and 0 or 1
    for i=0,emu.getMemorySize(mt.nesPrgRom)-1 do bytes[i+1]=string.char(cdl[i+origin] or 0) end
    store("prg.cdl",table.concat(bytes))
    audio:close();mapping:close();store("frames.txt",tostring(frame));emu.stop(0)
  end
end,emu.eventType.endFrame)
