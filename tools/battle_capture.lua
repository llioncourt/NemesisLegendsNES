local mt=emu.memType
local frame,entered,changed,previous,persist=0,false,nil,-1,0
local f=assert(io.open(OUT.."/late.wire","wb"))
local step=assert(io.open(OUT.."/progress.tsv","w"))
local function rd(addr) return emu.read(addr,mt.nesInternalRam)&255 end
local function region(addr,n,typ)
 local a={};for j=0,n-1 do a[#a+1]=string.char(emu.read(addr+j,typ)&255) end
 return table.concat(a)
end
emu.addEventCallback(function()
 local active=frame>730
 local phase=frame%444
 local vertical=not G2 and SLOT%2==1
 local up=phase<75 or (phase>=290 and phase<320)
 local down=(phase>=111 and phase<188) or (phase>=335 and phase<365)
 local back=(phase>=212 and phase<248)
 local forward=(phase>=252 and phase<285)
 emu.setInput({start=(frame==145 or frame==320 or frame==465),b=frame>330 and frame%5<3,a=frame>330 and frame%7<4,
   up=active and ((not vertical and up) or (vertical and forward)),down=active and ((not vertical and down) or (vertical and back)),
   left=active and ((vertical and up) or (not vertical and back)),right=active and ((vertical and down) or (not vertical and forward))},0)
end,emu.eventType.inputPolled)
step:write("frame\tstage\tpage\tpixel\tevent_ordinal\tstage_control\n")
emu.addEventCallback(function()
 frame=frame+1
 if frame>96 and frame<=530 then
  emu.write(SELECTOR,SLOT,mt.nesInternalRam)
  if G2 then emu.write(0x50,SLOT,mt.nesInternalRam) end
 end
 if frame>330 then emu.write(GUARD,G2 and 1 or 90,mt.nesInternalRam) end
 local current=rd(SELECTOR);local pg=rd(WORLD);local sub=rd(PIX);local ordinal=rd(ORD)
 if frame>=736 and current==SLOT then entered=true end
 if frame>750 and entered and current~=SLOT and not changed then changed=frame end
 local pos=pg*256+sub
 if pos==previous then persist=persist+1 else persist=0 end
 previous=pos
 if frame%48==0 then step:write(table.concat({frame,current,pg,sub,ordinal,rd(G2 and 0x3d or 0x2c)},"\t").."\n") end
 if entered and current==SLOT and frame%64==0 and ((pg>=ENDING-2) or (pg>=2 and persist>=180) or (frame%640==0)) then
  local png=emu.takeScreenshot();local state=emu.getState()
  local bank=state["ppu.control.backgroundPatternAddr"]
  f:write(string.pack("<I4BBBI2I4",frame,rd(0xfd),rd(0xfc),current,bank,#png),region(0,2048,mt.nesInternalRam),region(0,16384,mt.nesPpuDebug),region(0,256,mt.nesSpriteRam),png)
 end
 if frame>=LIMIT or (changed and frame>=changed+180) then
  f:close();step:close()
  local q=assert(io.open(OUT.."/end.tsv","w"));q:write(frame,"\t",changed or -1,"\n");q:close();emu.stop(0)
 end
end,emu.eventType.endFrame)
