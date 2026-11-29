local function arm_video_sample()
 local state=emu.getState()
 local p=emu.convertAddress(0,mt.nesPpuMemory)
 local h=state["ppu.control.largeSprites"] and 16 or 8
 local a=state["ppu.control.spritePatternAddr"] or 0
 return string.pack("<I4I4BI2",frame,p.address,h,a)..mem(0x3f10,16,mt.nesPpuDebug)
end
