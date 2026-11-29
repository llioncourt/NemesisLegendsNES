local mt=emu.memType
local cpu=emu.cpuType.nes
local frame,seen,restore=0,{},nil
local readlog=assert(io.open(OUT.."/order.tsv","w"))
local video=assert(io.open(OUT.."/video.tsv","w"))
local files={}
local callback=nil
local function rd(a) return emu.read(a,mt.nesInternalRam)&255 end
local function rb(a) return emu.read(a,mt.nesDebug)&255 end
local function buf(a,n)
 local t={}
 for i=0,n-1 do t[i+1]=string.char(emu.read(a+i,mt.nesPpuDebug)&255) end
 return table.concat(t)
end
local function physical(a,t)
 local c=emu.convertAddress(a,t)
 if c then return c.address end
 return -1
end
local function save(data,kind)
 local key=kind..data
 if files[key] then return files[key] end
 local n=(files[kind] or 0)+1
 local name=kind.."-"..n..".bin"
 local h=assert(io.open(OUT.."/"..name,"wb"));h:write(data);h:close()
 files[kind]=n;files[key]=name
 return name
end
readlog:write("frame\tstage\toriginal\tindex\torder\tvalue\tprg\tsub\n")
video:write("frame\tstage\tindex\tread_frame\tworld\tpixel\tloader\tsub\tscanline\tdot\tppu_fetch\tbg\tphysical\tthreshold_a\tthreshold_b\tprofile\tnametables\tbacking\n")
-- The original LDY still executes, followed by LDA (zp),Y. Restore the RAM
-- byte immediately after LDY, before the selector can affect another system.
emu.addMemoryCallback(function()
 if ASSIST<0 or rd(SELECTOR)~=SLOT or rd(PAGE)~=ASSIST-1 then return end
 if rd(ORDERZP)+256*rd(ORDERZP+1)~=ORDER then return end
 restore=rd(PAGE)
 emu.write(PAGE,ASSIST,mt.nesInternalRam)
end,emu.callbackType.exec,READER-2,READER-2,cpu)
emu.addMemoryCallback(function()
 local old=restore
 if old then emu.write(PAGE,old,mt.nesInternalRam);restore=nil end
 if rd(SELECTOR)~=SLOT or rd(ORDERZP)+256*rd(ORDERZP+1)~=ORDER then return end
 local p=emu.getState()["cpu.y"]
 if not TARGET[p] then return end
 if not seen[p] then
  seen[p]=frame
  readlog:write(table.concat({frame,SLOT,old or p,p,ORDER,rb(ORDER+p),physical(ORDER+p,mt.nesMemory),rd(SUB)},"\t").."\n")
 end
end,emu.callbackType.exec,READER,READER,cpu)
-- Read a nametable fetch during rendering. Separate tables, palette and pattern
-- snapshots are from this same callback, before the next PPU memory cycle.
local function collect(p,a)
 local st=emu.getState()
 local y=st["ppu.scanline"]
 if y==nil or y<80 or y>140 or (a&1023)>=960 then return false end
 local bg=st["ppu.control.backgroundPatternAddr"]
 local phys={}
 for i=0,3 do phys[i+1]=physical(bg+1024*i,mt.nesPpuMemory) end
 local pat=buf(bg,4096)
 local backing={}
 for i=1,4 do
  local raw={}
  for j=0,1023 do raw[j+1]=string.char(emu.read(phys[i]+j,G2 and mt.nesChrRom or mt.nesChrRam)&255) end
  backing[i]=table.concat(raw)
 end
 local raw=table.concat(backing)
 assert(raw==pat,"Physical CHR disagrees with PPU")
 local backingfile=save(raw,"physical")
 local f=save(pat..buf(0x3f00,16),"profile")
 local n=save(buf(0x2000,4096),"nt")
 video:write(table.concat({frame,rd(SELECTOR),p,seen[p],rd(WORLD),rd(WORLD-1),rd(PAGE),rd(SUB),y,st["ppu.cycle"] or -1,a,bg,table.concat(phys,","),rd(THLO),rd(THHI),f,n,backingfile},"\t").."\n")
 return true
end
CONTROLS
local offsets={}
for _,v in ipairs({1,3,8,16,32,48,55,63,72,81,96,120,150,180,214,248,288,320,368,416,480,544,608,672,736,800}) do offsets[v]=true end
for i=1,36 do offsets[i]=true end
emu.addEventCallback(function()
 frame=frame+1
 if frame>96 and frame<=530 then
  emu.write(SELECTOR,SLOT,mt.nesInternalRam)
  if G2 then emu.write(0x50,SLOT,mt.nesInternalRam) end
 end
 if frame>330 then emu.write(GUARD,G2 and 1 or 90,mt.nesInternalRam) end
 if callback then
  emu.removeMemoryCallback(callback,emu.callbackType.read,0x2000,0x2fff,cpu,mt.nesPpuMemory);callback=nil
 end
 if rd(SELECTOR)==SLOT then
  for p,start in pairs(seen) do
   if offsets[frame-start] then
    local k,done=0,false
    callback=emu.addMemoryCallback(function(a)
     if done then return end
     k=k+1
     if k%65==0 then done=collect(p,a) end
    end,emu.callbackType.read,0x2000,0x2fff,cpu,mt.nesPpuMemory)
    break
   end
  end
 end
 if frame>=LIMIT then readlog:close();video:close();emu.stop(0) end
end,emu.eventType.endFrame)
