"""Áudio de consulta sintetizado diretamente das notas e das tabelas de onda extraídas."""
import io
import sys
import wave
import numpy as np
from asset_rom import *

RATE=16000
SCOPE="Síntese da transcrição tonal. Durações e pausas vêm da partitura. PSG em onda quadrada, APU em pulso/triângulo, SCC com tabela do cartucho quando selecionada. Os envelopes de volume, modulações e ruído não fazem parte desta audição."

def wave_choices(row,raw,ch):
    if row["platform"]!="MSX" or row["game"]=="gradius" or ch.get("channel",0)<3:return []
    bank,table=(10,0x7904) if row["game"]=="nemesis3" else (4,0x6000)
    tab=8192*bank+(table&8191)
    choices=[]
    for t,a,hx in ch.get("original_events_tick_cpu_bytes",[]):
        cmd=bytes.fromhex(hx)
        if len(cmd)!=2 or cmd[0]!=248 or cmd[1]>=128:continue
        loc=tab+2*cmd[1];ptr=int.from_bytes(raw[loc:loc+2],"little")
        if not 0x6000<=ptr<0xc000:continue
        o=bank*8192+(ptr-0x6000)
        wav=np.frombuffer(raw[o:o+32],np.int8).astype(np.float32)/128.
        choices.append((t,loc,o,wav))
    return choices

def synth(row,raw,channels,tps,notes_only=False):
    length=max((c["ticks"] for c in channels),default=0)
    if not length or not any(c["notes"] for c in channels):return None,[]
    output=np.zeros(round(length*RATE/tps),np.float32);sources=set()
    msx=row["platform"]=="MSX"
    for idx,ch in enumerate(channels):
        waves=wave_choices(row,raw,ch)
        k=0;signal=None;channel=ch.get("channel",idx)
        for start,end,note in ch["notes"]:
            while k<len(waves) and waves[k][0]<=start:
                _,pointer,o,signal=waves[k];sources.add((pointer,o));k+=1
            a=round(start*RATE/tps);z=round(end*RATE/tps)
            if z<=a:continue
            cycles=np.arange(z-a,dtype=np.float64)*(440.*2**((note-69)/12.)/RATE)
            phase=cycles%1.
            if signal is not None:
                values=signal[(phase*32).astype(np.uint8)]
            elif not msx and channel==2:
                values=1.-4.*np.abs(phase-.5)
            else:
                values=np.where(phase<(.5 if msx else .25),1.,-1.)
            # Rampa curta exclusiva da audição para evitar estalos na borda das notas.
            ramp=min(12,(z-a)//2)
            if ramp:
                shape=np.arange(ramp)/ramp;values[:ramp]*=shape;values[-ramp:]*=shape[::-1]
            output[a:z]+=values
    peak=np.max(np.abs(output),initial=0)
    if peak:output*=0.82/peak
    stream=io.BytesIO()
    with wave.open(stream,"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(RATE)
        w.writeframes(np.clip(output*32767,-32767,32767).astype("<i2").tobytes())
    return stream.getvalue(),sorted(sources)

def run(row):
    book=AssetBook(row,"audicoes");directory=book.root
    collection=read(directory/"index-audio.json")["assets"];scores={}
    for item in collection:
        if item["category"]!="partituras":continue
        score=read(ROOT/item["file"]);scores[score["request_or_descriptor"]]=item,score
    def produce(key,label,entries,role):
        rate=entries[0][1]["nominal_ticks_per_second"]
        tracks=[ch for _,score in entries for ch in score["channels"]]
        data,waves=synth(row,book.raw,tracks,rate)
        if data:
            src={"partituras":[i["id"] for i,s in entries],"ticks_per_second":rate}
            if waves:src["wave_pointer_and_32byte_sample_files"]=waves
            book.add("audio",key,label,data,src,role=role,group=key,extension="wav",detail={"method":SCOPE,"sample_rate":RATE})
    for i,entry in scores.items():
        key=f"som-{i:02x}"
        produce(key,f"Audição tonal 0x{i:02X}",[entry],"audio.tonal")
    for item in collection:
        if item["category"]!="midi" or not item["group"].startswith("grupo-"):continue
        n=len(item["source"]["descriptor_offsets"]);i=int(item["group"].rsplit("-",1)[1],16)
        produce(item["group"],item["name"].replace("Pedido","Audição do pedido"),[scores[j] for j in range(i,i+n)],"audio.tonal.group")
    book.finish()

def pair():
    import copy
    rows={r["id"]:r for r in corpus()}
    msx=next(r for r in rows.values() if r["platform"]=="MSX" and r["game"]=="salamander")
    nes=next(r for r in rows.values() if r["platform"]=="NES" and r["game"]=="salamander" and r["region"]=="USA")
    matches=read(ROOT/"Comparacao/assets-em-comum.json")
    p=next(m for m in matches if m["msx"]==msx["id"]+"/partituras/som-21" and m["nes"]==nes["id"]+"/partituras/som-3c")
    d=p["detail"];refs=[];origin=ROOT/"Comparacao"
    for platform,row in (("MSX",msx),("NES",nes)):
        item=p[platform.lower()];key=item.split("/")[-1]
        s=read(base(row)/"AssetsROM"/row["id"]/"partituras"/(key+".json"))
        c=copy.deepcopy(s["channels"][d[platform+"_channel_index"]]);i=d[platform+"_first_note"]
        c["notes"]=c["notes"][i:i+d["length"]];t0=c["notes"][0][0];c["ticks"]=c["notes"][-1][1]-t0
        for nt in c["notes"]:nt[0]-=t0;nt[1]-=t0
        for event in c.get("original_events_tick_cpu_bytes",[]):event[0]-=t0
        wav,_=synth(row,(ROOT/row["rom"]).read_bytes(),[c],s["nominal_ticks_per_second"])
        path=origin/("salamander-200-notas-"+platform.lower()+".wav")
        write(path,wav);refs.append({"id":item,"revision":row["name"],"audio":rel(path),"sha256":sha(wav),"ticks":c["ticks"]})
    dump(origin/"salamander-200-notas.json",dict(partes=refs,comparacao=p,metodo=SCOPE))

if __name__=="__main__":
    if sys.argv[1:]==["par"]:pair()
    else:
        for row in corpus():
            if len(sys.argv)==1 or sys.argv[1] in row["id"]:run(row)
