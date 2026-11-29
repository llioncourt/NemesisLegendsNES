-- Controle do jogador para Gradius II, fase 5.
local function aim_gauntlet()
 if rd(0x78)<5 or rd(0x684+17)~=0x68 then
  local phase=frame%444;local active=frame>730
  emu.setInput({start=(frame==145 or frame==320 or frame==465),b=frame>330 and frame%5<3,a=frame>330 and frame%7<4,
   up=active and (phase<75 or (phase>=290 and phase<320)),down=active and ((phase>=111 and phase<188) or (phase>=335 and phase<365)),
   left=active and phase>=212 and phase<248,right=active and phase>=252 and phase<285},0)
  return
 end
 local target=110
 local px=rd(0x4bf)
 local py=rd(0x499)
 if rd(0x78)>=4 then
  local best=-1
  for i=0,17 do
   local k=rd(0x684+i);local x=rd(0x4c0+i);local y=rd(0x49a+i)
   if rd(0x5d0+i)>0 and y>=12 and y<212 and x>px+5 then
    local priority=(k==0x68 and 1200 or 0)+(i<3 and 350 or 0)+x
    if priority>best then best=priority;target=y end
   end
  end
  if best<0 then target=45+math.abs((frame%460)-230)*0.61 end
 end
 emu.setInput({start=(frame==145 or frame==320 or frame==465),b=frame>330 and frame%4<2,a=frame>330 and frame%6<3,
    left=frame>740 and px>9,up=frame>740 and py>target+1,down=frame>740 and py<target-1},0)
end
emu.addEventCallback(aim_gauntlet,emu.eventType.inputPolled)
