local mt=emu.memType
local seq,blocked,frame=0,true,0
local selected,flag=nil,nil
local out=assert(io.open(OUTPUT,"wb"))
local function rd(a) return emu.read(a,mt.nesInternalRam)&255 end
local function put(a,v) emu.write(a,v,mt.nesInternalRam) end
local function hook(a,fn) emu.addMemoryCallback(fn,emu.callbackType.exec,a,a,emu.cpuType.nes) end
hook(0x07e0,function()
 if blocked then seq=seq+1 end
 if seq>#CASES then out:close();emu.stop(0);return end
 blocked=not blocked;selected=CASES[seq];flag=nil
 local adr,chunk,scroll,count=table.unpack(selected)
 for i=0,0xff do put(i,0) end
 for i=0x200,0x7df do put(i,0) end
 for i=0x100,0x1df do put(i,0) end
 put(STAGE,SLOT)
 if CN then
  put(0x1b,0x80);put(0x61,2*chunk);put(0x3e,scroll&255);put(0x3f,scroll>>8);put(0x6a,adr&255);put(0x6b,adr>>8);put(0x7df,count-1)
 else
  put(10,adr&255);put(11,adr>>8);put(AXIS,VERT)
 end
 if blocked then for k=0,SLOTS-1 do put(ACTIVE+k,1) end end
 out:write(string.pack("<I2BBB",seq,blocked and 1 or 0,255,0))
end)
local function birth(reg)
 if not selected then return end
 out:write(string.pack("<I2BBB",seq,blocked and 1 or 0,reg,6))
 out:write(string.pack("<BBBBBB",reg,rd(TYPE+reg),rd(XPOS+reg),rd(YPOS+reg),rd(STATE+reg),rd(VARIANT+reg)))
end
if CN then
 for _,a in ipairs(EXITS) do hook(a,function() birth(emu.getState()["cpu.x"]) end) end
else
 hook(ALLOC,function() flag=emu.getState()["cpu.x"] end)
 hook(FINISH,function() if flag then birth(flag);flag=nil end end)
end
emu.addEventCallback(function()
 frame=frame+1
 if frame>1200 then out:close();emu.stop(4) end
end,emu.eventType.endFrame)
