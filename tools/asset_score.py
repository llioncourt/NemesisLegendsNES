"""Partituras dos cartuchos. Leitura de operandos, chamadas, repetições e notas sem executar CPUs."""
import math
import sys
from asset_rom import *
from music import notes_to_midi


def note_from_period(period,clock=1789772.5,div=16):
    if period<=0:return None
    n=round(69+12*math.log2(clock/(div*period*440)))
    return n if 0<=n<=127 else None

def spanmap(offsets):
    out=[]
    for a in sorted(set(offsets)):
        if out and out[-1][0]+out[-1][1]==a:out[-1][1]+=1
        else:out.append([a,1])
    return out

def save_score(b,number,channels,src,rate,component=""):
    group=f"som-{number:02x}"
    events=[c["notes"] for c in channels]
    data={"request_or_descriptor":number,"nominal_ticks_per_second":rate,"channels":channels,
          "fields_notes":["start_tick","end_tick","MIDI_note"],"scope":component}
    b.add("partituras",group,f"Sequência sonora 0x{number:02X}",data,src,role="audio.events",group=group)
    if any(events):
        b.add("midi",group,f"Transcrição tonal 0x{number:02X}",notes_to_midi(events,rate),src,extension="mid",
              role="audio.midi",group=group,detail={"scope":"notas e pausas; timbres, envelopes e percussão preservados nos comandos de origem","channels":len(channels)})


def msx_scc(b,game):
    sys.path.insert(0,str(ROOT/"vendor"/("msx-"+game)/"tools"))
    import bloques as B
    assert B.ROM==b.raw
    B.ROM=b.raw
    n3=game=="nemesis3"
    gr2=game=="gradius2"
    if not n3:import lectores as reader
    first=10 if n3 else 4
    v=B.Ventana((first,first+1,first+2))
    table,count,periodtable=(0x7504,0x53,0x64dd) if n3 else (0x6612,0x43,0x6a32) if gr2 else (0x663e,0x59,0x6aaf)
    def offset(a):
        assert 0x6000<=a<0xc000
        return v.banco(a)*8192+(a&8191)
    def track(a,ch,third):
        t=0;octave=0;unit=fixed=1;mode=d=e=0;ret=0;loops=[0,0];per=0;volume=0
        events=[];notes=[];seen={};used=set();loop=None
        end="fim"
        while True:
            if not 0x6000<=a<0xc000:
                end="endereço fora da janela";break
            key=(a,mode,d,e,ret,tuple(loops),octave,unit,fixed,per,volume)
            if key in seen:
                end="loop";loop=[seen[key],t];break
            seen[key]=t
            c=v(a)
            if c==255:
                used.add(offset(a));events.append([t,a,"ff"]);break
            if c>=0xd0:
                q=v(a+1)
                if not n3:
                    n,mode,d,e=reader.orden(c,q,mode,d,e)
                else:
                    n=1
                    if c in (0xd6,0xd7,0xdd):n=3
                    elif c in (0xdb,0xde):n=2 if c==0xdb else 1
                    elif c<=0xdf:pass
                    elif c<=0xe3:
                        d=c&3;n=1 if not d else 2;e&=~0x40
                    else:
                        n=[2,4,3,2,1,2,2,3,1,2,2,1,1,2,2,1,1,1,1,2,2,3,1,4,4,3,2][c-0xe4]
                        if c==0xf8 and q&128:n=3
                        if c==0xf4:e|=0x40
                        if c==0xf5:e|=0x20
                        if c==0xf6:e&=0x9f
                        if c==0xfe:mode=q
                if c<=0xd5:octave=c&15
                if 0xe1<=c<=0xe3:fixed=q or 256
                if c==0xe9:unit=q or 256
                nxt=a+n
                if c==0xf9:ret=nxt;nxt=v.w(a+1)
                elif c==0xfa:
                    if not ret:end="retorno sem chamada";break
                    nxt=ret
                elif c in (0xfb,0xfc):
                    j=c-0xfb;loops[j]=(loops[j]+1)&255
                    if loops[j]!=q:nxt=v.w(a+2)
                    else:loops[j]=0
                elif c==0xfd:nxt=v.w(a+1)
            else:
                if n3:n=(1 if mode&1 or mode&0x1c else (2 if (d&3)>=2 and not e&0x60 else 1) if mode&2 else 0)
                else:n=reader.largo_nota(mode,d,e)
                if not n:end="modo sem leitura";break
                note=None
                if mode&1 or mode&0x1c:
                    ticks=(unit%256)*((c&15)+1) if n3 else (unit*((c&15)+1))%256
                    ticks=ticks or (65536 if n3 else 256)
                    if mode&1 and c>>4<12:
                        period=v(periodtable+(c>>4))<<octave
                        note=note_from_period(period)
                else:
                    ticks=fixed
                    if d&3>=2:
                        if n==2:per=((c&15)<<8)|v(a+1);volume=c>>4
                        elif e&(0x80 if gr2 else 0x40):per=(per&0xf00)|c
                        else:per=((c&15)<<8)|(per&255);volume=c>>4
                    elif d&3==1:volume=c&15
                    else:volume=0
                    if volume and per:
                        note=note_from_period(per,3579545 if ch>=3 else 1789772.5,32 if ch>=3 else 16)
                if note is not None:notes.append([t,t+ticks,note])
                nxt=a+n
            ofs=offset(a)
            events.append([t,a,b.raw[ofs:ofs+n].hex()])
            used.update(range(ofs,ofs+n))
            if c<0xd0:t+=ticks
            a=nxt
            if len(seen)>100000:raise ValueError(("partitura sem limite",game,a))
        return {"channel":ch,"notes":notes,"original_events_tick_cpu_bytes":events,"ticks":t,"stop":end,"loop_ticks":loop},used
    from functools import lru_cache
    track=lru_cache(maxsize=None)(track)
    requests=list(range(1,count+1))
    if n3:
        requests=list(range(1,0x53))
        ptr54=offset(table+2*0x54);target54=int.from_bytes(b.raw[ptr54:ptr54+2],"little")
        b.add("audio-controle","pedido-54","Pedido 0x54 · ponteiro fora da janela de áudio",
              {"valor":target54,"valida_como_partitura":False},{"pointer_file":ptr54,"cpu":table+2*0x54})
        for k in (0x53,0x81,0x82,0x83,0x84,0x85):
            address={0x53:0x603e,0x81:0x606b,0x82:0x6070,0x83:0x605c,0x84:0x6061,0x85:0x6066}[k]
            loc=first*8192+(address&8191)
            b.add("audio-controle",f"comando-{k:02x}",f"Comando do driver 0x{k:02X}",
                  {"bytes":b.raw[loc:loc+5].hex(),"entry_cpu":address},msx_source(first,address,5))
    for k in requests:
        third=first+2 if not n3 or k<0x3d else 13 if k<0x44 else 9 if k<0x4b else 25
        v=B.Ventana((first,first+1,third))
        p=v.w(table+2*k);mask=v(p);n=mask.bit_count()
        assert 0x6000<=p<0xc000
        src={"pointer_offset":offset(table+2*k),"header_file":offset(p),"header":b.raw[offset(p):offset(p)+2+n*2].hex(),"pitch_table":offset(periodtable)}
        channels=[];used=set();j=0
        for ch in range(8):
            if mask&(128>>ch):
                a=v.w(p+2+2*j);j+=1
                tr,spans=track(a,ch,third);channels.append(tr);used.update(spans)
        src["sequence_ranges"]=spanmap(used)
        src["bank_6000_8000_a000"]=[first,first+1,third]
        save_score(b,k,channels,src,60,"canais selecionados pela máscara do cartucho")
    wave_table=0x7904 if n3 else 0x6000
    pointer_count=140 if n3 else 64 if gr2 else 41
    wave_window=B.Ventana((first,first+1,first+2))
    pointers=[wave_window.w(wave_table+2*i) for i in range(pointer_count)]
    locations=sorted(set(pointers)) if n3 else range(0x6080,0x6480,32) if gr2 else range(0x6052,0x6472,32)
    for addr in locations:
        o=first*8192+addr-0x6000
        src={"file_offset":o,"length":32,"pointer_file_offsets":[first*8192+wave_table-0x6000+2*j for j,p in enumerate(pointers) if p==addr]}
        b.add("instrumentos",f"onda-{o:x}",f"Onda SCC 0x{o:X}",b.raw[o:o+32],src,detail={"format":"32 amostras PCM de 8 bits com sinal"})


def early_msx(b):
    # As entradas da tabela são endereços de canais. Uma requisição pode abrir 1, 2 ou 3 canais consecutivos.
    delta=7*8192-0x8000
    v=lambda a:b.raw[delta+a]
    w=lambda a:v(a)+256*v(a+1)
    from functools import lru_cache
    @lru_cache(None)
    def track(start):
        a=start;t=0;octave=0;unit=0;length=1;mode=0;count=0;notes=[];events=[];seen={};loop=None
        melodic=v(start)>>4 in (0xd,0xe,0xf) and v(start)!=255
        while True:
            key=(a,octave,unit,length,mode,count)
            if key in seen:loop=[seen[key],t];break
            seen[key]=t
            at=a;c=v(a);byte=c;note=None;ticks=0
            if c==255:
                events.append([t,at,"ff"]);break
            if c==254:
                count+=1
                difference=(count-v(a+1))&255
                count=count if difference==0 or difference&128 else count-1
                if count==v(a+1) and count!=0:
                    count=0;a+=4
                else:a=w(a+2)
                events.append([t,at,b.raw[delta+at:delta+at+4].hex()]);continue
            if melodic:
                if c>>4==13:unit=c&15;a+=1;c=v(a)
                if c>=240:a+=2;c=v(a)
                if c>=224:
                    if c&8:
                        a+=1;events.append([t,at,b.raw[delta+at:delta+a].hex()]);continue
                    octave=c&15;a+=1;c=v(a)
                ticks=(unit*((c&15)+1))%256 or 256
                if c>>4<12:note=note_from_period(v(0x831e+(c>>4))<<octave)
                a+=1
            else:
                if c>>4==2:
                    mode=c;a+=1;length=v(a) or 256;a+=1
                    if mode&8:a+=2
                ticks=length
                if byte!=0x20:
                    if v(a)>>4==1:a+=1
                    high=v(a);per=((high&15)<<8)|v(a+1)
                    if high>>4:note=note_from_period(per)
                    a+=2
            events.append([t,at,b.raw[delta+at:delta+a].hex()])
            if note is not None:notes.append([t,t+ticks,note])
            t+=ticks
            if len(seen)>90000 or not 0x8000<=a<0xc000:raise ValueError(("fluxo PSG",a))
        return {"notes":notes,"ticks":t,"original_events_tick_cpu_bytes":events,"loop_ticks":loop,"stop":"loop" if loop else "fim","dialect":"notes" if melodic else "period"}
    for k in range(1,80):
        n=1 if k<0x16 else 2 if k<0x26 else 3
        if k+n>80:continue
        channels=[track(w(0x8328+2*(k+j))) for j in range(n)]
        src={"pointer_file":delta+0x8328+2*k,"channel_stream_file":[delta+w(0x8328+2*(k+j)) for j in range(n)],"pitch_table":delta+0x831e,"cpu_to_file_add":delta}
        save_score(b,k,channels,src,60,"pedido PSG; canais contíguos a partir do índice")


if __name__=="__main__":
    for row in corpus():
        if len(sys.argv)>1 and sys.argv[1] not in row["id"]:continue
        if row["platform"]=="NES":
            from asset_nes_scores import run
            run(row)
            continue
        b=AssetBook(row,"audio")
        if row["game"]=="gradius":early_msx(b)
        else:msx_scc(b,row["game"])
        b.finish()
