local root,curr,serial,pending=nil,nil,0,nil
local wavefile=assert(io.open(OUT.."/triggers.tsv","w"))
local births=assert(io.open(OUT.."/members.tsv","w"))
wavefile:write("seq\tframe\tstage\tchunk\tcamera\tcpu\tprg\tfirst\tcommand\n")
births:write("seq\tframe\tstage\tslot\ttype\tx\ty\tstate\tvariant\tsource_pc\n")
local function hook(at,fn) return emu.addMemoryCallback(fn,emu.callbackType.exec,at,at,emu.cpuType.nes) end
local function word(a) return rd(a)+256*rd(a+1) end
local function rb(a) return emu.read(a,mt.nesDebug)&255 end
hook(TRIGGER,function()
 if rd(SELECTOR)~=SLOT then curr=nil;return end
 local adr,chunk,cam
 if CN then
  adr=word(0x6a);chunk=rd(0x61)//2;cam=word(0x3e)
 else
  adr=word(10)+rd(CURSOR);chunk=rd(WORLD);cam=chunk*(VERT and 240 or 256)+rd(WORLD-1)
 end
 if adr<0x8000 or rb(adr)==255 then curr=nil;return end
 serial=serial+1;curr=serial;pending=nil
 local prg=emu.convertAddress(adr,mt.nesMemory).address
 wavefile:write(table.concat({serial,frame,SLOT,chunk,cam,adr,prg,rb(adr),rb(adr+1)},"\t").."\n")
end)
local function member(x,pc)
 if not curr or rd(SELECTOR)~=SLOT then return end
 births:write(table.concat({curr,frame,SLOT,x,rd(TYPE+x),rd(XPOS+x),rd(YPOS+x),rd(ACTIVE+x),rd(VARIANT+x),pc},"\t").."\n")
end
if CN then
 -- Each callback is on the RTS reached after type and both coordinates were written.
 for _,pc in ipairs(RETURNS) do hook(pc,function() member(emu.getState()["cpu.x"],pc) end) end
else
 hook(ALLOC,function() pending=emu.getState()["cpu.x"] end)
 hook(FINISH,function() if pending then member(pending,FINISH);pending=nil end end)
end
local function close_waves() wavefile:close();births:close() end
