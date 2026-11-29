"""Sequenciadores Konami. Interpreta apenas dados de partitura de cada canal APU."""
from asset_rom import *
from cartridge_audio_layout import layout
from asset_score import note_from_period,save_score,spanmap
from music import notes_to_midi


def read_channel(mem,ptr,channel,game,periods,clock):
    g2=game=="gradius2";lf=game=="salamander"
    a=ptr;t=0;events=[];notes=[];used=set();seen={};loop=None
    getword=lambda x:mem[x]|(mem[x+1]<<8)
    if not g2 and mem[a]==0:return {"channel":channel,"notes":[],"events":[],"ticks":0,"stop":"silêncio","loop":None},used
    raw=mem[a]<0x30 if g2 else mem[a]>>4==2 or channel==3
    count=ret=repeat=unit=octave=volume=transpose=0
    while True:
        if a<0x8000 or a>=65535:
            stop="endereço fora da partitura";break
        state=(a,raw,unit,octave,volume,transpose,ret,count,repeat)
        if state in seen:
            stop="loop";loop=[seen[state],t];break
        seen[state]=t
        c=mem[a];hi,lo=c>>4,c&15
        n=1;nxt=None;note=None;ticks=0;kind="comando"
        if c==255:
            if ret:
                nxt,ret=ret,0;kind="retorno"
            else:
                events.append([t,a,"ff","fim"]);used.add(a);stop="fim";break
        elif c==253:
            n=3;nxt=getword(a+1);ret=a+3;kind="chamada"
        elif g2 and c==251:
            repeat=a+1;kind="início de repetição"
        elif c==254:
            goal=mem[a+1];step=(count+1)&255;difference=(step-goal)&255
            n=2 if g2 else 4
            if not difference:count=0
            elif difference&128:
                count=step;nxt=repeat if g2 else getword(a+2)
            else:
                nxt=getword(a+2);n=4
            kind="repetição"
        elif raw:
            if g2:
                if c==0xef and channel!=5:n=2
                elif c>=251:pass
                elif channel!=5 and c in (248,249,250):
                    n=2
                    if c==248:unit=mem[a+1]
                    if c==249:volume=mem[a+1]
                elif hi==0 and lo:
                    unit=lo
                    if channel==5:n=1
                    elif channel==2:n=2
                    else:n=3;volume=mem[a+1]
                else:
                    n=1 if channel==5 else 2
                    ticks=unit or 256;kind="ruído" if channel==5 else "período"
                    if channel!=5:
                        per=(lo<<8)|mem[a+1]
                        if hi or channel==2:note=note_from_period(per+1,clock,32 if channel==2 else 16)
            elif hi==2:
                unit=lo;volume=mem[a+1];n=2
            elif channel!=2 and c in (0x10,0x11) and (not lf or volume&16):
                n=1 if lf and c==0x11 else 2
            else:
                prefix=int(channel!=2 and bool(volume&16) and c==0xf8)
                n=2+prefix;ticks=unit or 256;kind="ruído" if channel==3 else "período"
                high=mem[a+prefix]
                per=((high&7)<<8)|mem[a+prefix+1]
                if channel!=3 and (not prefix or high>>4):note=note_from_period(per+1,clock,32 if channel==2 else 16)
        elif g2:
            if hi<12 or (channel==3 and hi<13) or hi==12:
                kind="percussão" if channel==3 else "pausa" if hi==12 else "nota"
                ticks=(unit*(lo+1))&255 or 256
                if channel!=3 and hi<12:
                    i=periods+2*(hi+transpose)
                    if 0x8000<=i<65535:
                        per=getword(i)>>(5-octave if octave<=5 else 16)
                        note=note_from_period(per+1,clock,32 if channel==2 else 16)
            elif hi==13:
                unit=lo;n=1 if channel==3 else 2 if channel==2 else 4
            elif hi==14:
                if channel==3:n=1
                elif lo<6:octave=lo
                elif lo in (6,7,8,9,10,12,15):n=2
                elif lo==11:n=2 if mem[a+1]==0 else 3
                if c==0xe6 and channel!=3:unit=mem[a+1]
                if c==0xea and channel!=3:
                    q=mem[a+1];transpose=-(q&127) if q&128 else q
            else:pass
        elif hi==13:
            unit=lo;n=2 if channel==2 else 4 if lf else 3
        elif hi==14:
            if lf and c in (0xe7,0xe8,0xe9,0xea):pass
            elif lf and c==0xeb:n=2 if mem[a+1]==255 else 3
            else:octave=lo
        elif hi==15:n=2
        else:
            ticks=(unit*(lo+1))&255 or 256
            kind="pausa" if hi==12 else "nota"
            if hi<12:
                i=periods+2*hi
                per=int.from_bytes(mem[i:i+2],"big")
                limit=5 if lf else 4
                per>>=limit-octave if octave<=limit else 16
                note=note_from_period(per+1,clock,32 if channel==2 else 16)
        events.append([t,a,mem[a:a+n].hex(),kind]);used.update(range(a,a+n))
        if note is not None and ticks:notes.append([t,t+ticks,note])
        t+=ticks;a=nxt if nxt is not None else a+n
        if len(events)>60000:
            stop="limite de eventos";break
    return {"channel":channel,"notes":notes,"events":events,"ticks":t,"stop":stop,"loop":loop,"format":"raw" if raw else "notes"},used


def run(row):
    b=AssetBook(row,"audio")
    img,m=layout(row);mem=bytes(32768)+img
    word=lambda a:int.from_bytes(mem[a:a+2],"little")
    a=m["init_cpu"];g=row["game"];g2=g=="gradius2";lf=g=="salamander"
    tab=word(a+0x1d if g=="gradius" else 0x8001 if g2 else a-2);count=136 if g2 else 71 if lf else 64
    off=lambda x:m["source_offsets"][(x-0x8000)//8192]+(x&8191)
    rate=50 if row["region"]=="Europe" else 60;clock=1662607 if rate==50 else 1789773
    if g2:periods=0x8c52
    elif lf:
        sig=bytes.fromhex("4a4a4a4a0aa8b9")
        pos=img.find(sig)
        # O opcode segue a leitura do byte de nota de (ZP),Y.
        matches=[i for i in range(len(img)-14) if img.startswith(sig,i) and img[i+9]==0x85 and img[i+11]==0xb9]
        assert len(matches)==1
        periods=word(0x8000+matches[0]+7)
    else:periods=tab-21
    descriptors=[(mem[tab+3*k],word(tab+3*k+1)) for k in range(count)]
    channels={}
    for k,(flags,ptr) in enumerate(descriptors[1:],1):
        ch=(flags&7) if g2 else (flags&63)//4
        data,used=read_channel(mem,ptr,ch,g,periods,clock)
        channels[k]=data
        src={"descriptor_offset":off(tab+3*k),"descriptor_bytes":mem[tab+3*k:tab+3*k+3].hex(),
             "stream_file":off(ptr),"pitch_table_file":off(periods),"file_ranges":spanmap(off(z) for z in used)}
        save_score(b,k,[data],src,rate,"descritor de canal do cartucho")
    for k in channels:
        flags=descriptors[k][0]
        if g2:n=1+((flags>>3)&3)
        elif lf:n=1+(flags>>6)
        else:n=3 if k+2<count and [descriptors[j][0] for j in range(k,k+3)]==[0,4,8] else 1
        if n<2 or k+n>count:continue
        tracks=[channels[j] for j in range(k,k+n)]
        if not any(ch["notes"] for ch in tracks):continue
        src={"descriptor_offsets":[off(tab+3*j) for j in range(k,k+n)],"request":0x80|k if g=="gradius" else k}
        b.add("midi",f"grupo-{k:02x}",f"Pedido 0x{src['request']:02X} · {n} canais",
              notes_to_midi([t["notes"] for t in tracks],rate),src,extension="mid",role="audio.midi",group=f"grupo-{k:02x}",
              detail={"scope":"notas dos canais; percussão, envelopes e comandos estão na partitura"})
    b.finish()

if __name__=="__main__":
    import sys
    for row in corpus():
        if row["platform"]=="NES" and (len(sys.argv)==1 or sys.argv[1] in row["id"]):run(row)

