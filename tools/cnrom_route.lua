local mt=emu.memType
local frame=0
local lastKey,started,changed,death=nil,nil,nil,nil
local guardWrites=0
local camera=assert(io.open(OUT.."/camera.bin","wb"))
local arms=assert(io.open(OUT.."/bracos.bin","wb"))
local log=assert(io.open(OUT.."/percurso.tsv","w"))
log:write("frame\tkind\tstage\tstate\tmode\tcamera_px\tloader_page\tloop\targument\n")
local function rd(a) return emu.read(a,mt.nesInternalRam)&255 end
local function put(a,v) emu.write(a,v,mt.nesInternalRam) end
local function note(k,x)
 log:write(table.concat({frame,k,rd(0x19),rd(0x1b),rd(0),rd(0x3e)+256*rd(0x3f),rd(0x55),rd(0x1a),x or 0},"\t").."\n")
end
local function mem(a,n,typ)
 local t={};for i=0,n-1 do t[i+1]=string.char(emu.read(a+i,typ)&255) end;return table.concat(t)
end
local function save(path,data) local f=assert(io.open(OUT.."/"..path,"wb"));f:write(data);f:close() end
local protected={0x1b,0x60,0x4c,0x100,0x160,0x140}
emu.addMemoryCallback(function()
 if frame>330 and rd(0x19)==SLOT and rd(0)==5 then
  death={};for i,a in ipairs(protected) do death[i]=rd(a) end
 end
end,emu.callbackType.exec,DEATH,DEATH,emu.cpuType.nes)
emu.addMemoryCallback(function()
 if death then
  for i,a in ipairs(protected) do put(a,death[i]) end
  guardWrites=guardWrites+1;death=nil
 end
end,emu.callbackType.exec,DEATH_TAIL,DEATH_TAIL,emu.cpuType.nes)
for _,at in ipairs(ADVANCES) do
 emu.addMemoryCallback(function()
  if started then note("incremento",at) end
 end,emu.callbackType.exec,at,at,emu.cpuType.nes)
end
emu.addEventCallback(function()
 local py=rd(0x320);local target=112
 if started then
  local nearest=255
  for k=12,21 do
   local ex,ey=rd(0x360+k),rd(0x320+k)
   if rd(0x120+k)>0 and ex>rd(0x360)+10 and ex<nearest and ey>30 and ey<219 then
    nearest=ex;target=ey
   end
  end
 end
 emu.setInput({start=(frame==145 or frame==320 or frame==465),a=frame>330 and frame%4<2,b=frame>330 and frame%6<3,
               up=started and py>target+1,down=started and py<target-1},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
 frame=frame+1
 if frame>=97 and frame<=530 then put(0x19,SLOT) end
 local stage,mode,state=rd(0x19),rd(0),rd(0x1b)
 if not started and frame>530 and stage==SLOT and mode==5 and state>=128 then started=frame;note("jogo") end
 if started and not changed and stage~=SLOT then changed=frame;note("mudanca",stage) end
 local key=state+256*stage+65536*rd(0x55)+16777216*mode
 if key~=lastKey then note("estado");lastKey=key end
 camera:write(string.pack("<BBBBBBBB",stage,mode,state,rd(0x3d),rd(0x3e),rd(0x3f),rd(0x55),rd(0x1a)))
 if SLOT==4 and started and stage==SLOT and mode==5 and frame%4==0 then
  local live=rd(0x600)+rd(0x630)+rd(0x660)+rd(0x690)
  if live>0 then
   arms:write(string.pack("<I4",frame),mem(0x600,192,mt.nesInternalRam),mem(0x200,256,mt.nesInternalRam),mem(0,256,mt.nesSpriteRam))
  end
 end
 if (changed and frame>=changed+3) or frame>=LIMIT then
  note("fim",guardWrites);camera:close();arms:close();log:close()
  save("termino.ppu",mem(0,16384,mt.nesPpuDebug));save("termino.ram",mem(0,2048,mt.nesInternalRam))
  save("termino.png",emu.takeScreenshot())
  emu.stop(0)
 end
end,emu.eventType.endFrame)
