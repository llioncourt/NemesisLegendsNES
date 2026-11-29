local marks={}
local pages=assert(io.open(OUT.."/telas.tsv","w"))
pages:write("frame\tstage\tcamera_pixel\tpage\tcontrol\tCHR_offset\tbackground_pattern\tlarge_sprites\tfile\n")
local function save_camera_page()
 local px=rd(0x3e)+256*rd(0x3f)
 local page=px//256
 if rd(0x19)~=SLOT or not started or rd(0)~=5 or rd(0x1b)<128 or rd(0x1b)>=160 or marks[page] or px%256<96 then return end
 local state=emu.getState()
 local chr=emu.convertAddress(0,mt.nesPpuMemory)
 if not chr then return end
 local stem=string.format("pagina-%02d-f%05d",page,frame)
 save(stem..".ppu",mem(0,16384,mt.nesPpuDebug))
 save(stem..".ram",mem(0,2048,mt.nesInternalRam))
 save(stem..".oam",mem(0,256,mt.nesSpriteRam))
 save(stem..".png",emu.takeScreenshot())
 pages:write(table.concat({frame,SLOT,px,page,rd(0x1b),chr.address,state["ppu.control.backgroundPatternAddr"],tostring(state["ppu.control.largeSprites"]),stem},"\t").."\n")
 marks[page]=true
end
