local requests=assert(io.open(OUT.."/audio.tsv","w"))
requests:write("frame\tstage\tcommand\treader_cpu\treader_prg\tcaller_cpu\tcaller_prg\n")
emu.addMemoryCallback(function()
 local addr=mapped(AUDIO_INIT,mt.nesMemory)
 if addr~=AUDIO_PRG then return end
 local q=emu.getState()
 local sp=q["cpu.sp"];local lo=rd(256+((sp+1)&255));local hi=rd(256+((sp+2)&255));local caller=(lo+256*hi-2)&65535
 requests:write(table.concat({frame,rd(SELECTOR),q["cpu.a"],AUDIO_INIT,addr,caller,mapped(caller,mt.nesMemory)},"\t").."\n")
end,emu.callbackType.exec,AUDIO_INIT,AUDIO_INIT,emu.cpuType.nes)
