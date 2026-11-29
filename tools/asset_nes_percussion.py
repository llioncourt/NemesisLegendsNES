"""Reconstrói os programas do canal de ruído e a pauta de bateria do Gradius II a partir da PRG."""
import io
import sys
import wave
from functools import lru_cache

import numpy as np
from asset_rom import AssetBook, ROOT, corpus, read
from asset_percussion import RATE, wav
from cartridge_audio_layout import layout

TIMER = {
    False:(4,8,16,32,64,96,128,160,202,254,380,508,762,1016,2034,4068),
    True:(4,8,14,30,60,88,118,148,188,236,354,472,708,944,1890,3778),
}
AUDITION = ("Síntese do canal de ruído isolado a partir do período, modo e volume do programa. "
            "O relógio e a tabela de períodos seguem a região. A fase inicial e a escala de saída são de referência.")


@lru_cache(None)
def bitstream(short):
    reg = 1
    states = []
    while True:
        states.append(1-(reg&1))
        reg = (reg >> 1) | (((reg ^ (reg >> (6 if short else 1))) & 1) << 14)
        if reg == 1:break
        assert len(states)<32768
    return np.array(states,dtype=np.uint8)


def noise_audio(data, pal, hz):
    cpu = 1662607 if pal else 1789773
    signal=np.zeros(round(data["ticks"]*RATE/hz))
    phase=0.0
    for e in data["steps"]:
        a=round(e["tick"]*RATE/hz);end=round((e["tick"]+e["duration"])*RATE/hz)
        times=np.arange(end-a)/RATE
        seq=bitstream(e["short_mode"]);freq=cpu/TIMER[pal][e["timer_index"]]
        gate=seq[np.floor(phase+times*freq).astype(int)%len(seq)]
        phase=(phase+len(times)*freq/RATE)%len(seq)
        vol=e["volume_register"]&15
        if not e["constant"]:
            steps=np.floor(times*(4*hz)/(1+vol)).astype(int)
            vol=15-(steps%16 if e["loop_or_halt"] else np.minimum(15,steps))
        signal[a:end]=(gate.astype(float)*2-1)*vol/15
    return signal


def decode_noise(row, b, cue, c, phys, hz):
    g2=row["game"]=="gradius2"
    sal=row["game"]=="salamander"
    volume=48 if g2 else None
    unit=0
    delta=0
    controls=[]
    steps=[]
    for tick,pc,h,kind in c["events"]:
        v=bytes.fromhex(h);at=phys(pc);op=v[0]
        assert b.raw[at:at+len(v)]==v
        if kind!="ruído":
            controls.append({"tick":tick,"file_offset":at,"bytes":h,"kind":kind})
            if kind=="comando":
                if g2 and 0<op<16:unit=op
                elif not g2 and op>>4==2:unit=op&15;volume=v[1]
                elif op==0x11 and sal:delta=1
            continue
        if g2:
            assert len(v)==1 and volume==48
            vol=48|(op>>4);reg=op&15
        else:
            assert volume is not None
            assert len(v)==2 or (len(v)==3 and op==0xf8)
            high,low=v[-2:]
            vol=(volume&240)|(high>>4) if volume&16 else volume
            reg=(low+delta)&255
        steps.append({"tick":tick,"duration":unit or 256,"file_offset":at,"bytes":h,
                      "volume_register":vol,"constant":bool(vol&16),"loop_or_halt":bool(vol&32),
                      "period_register":reg,"timer_index":reg&15,"short_mode":bool(reg&128)})
    assert all(a["tick"]+a["duration"]==z["tick"] for a,z in zip(steps,steps[1:]))
    assert not steps or steps[-1]["tick"]+steps[-1]["duration"]==c["ticks"]
    d={"ticks":c["ticks"],"ticks_per_second":hz,"loop_ticks":c["loop"],"commands":controls,"steps":steps}
    src={**cue["source"],"score_asset":cue["id"]}
    key=cue["group"]+"-ruido"
    item=b.add("ruidos",key,"Canal de ruído · descritor "+cue["group"][-2:].upper(),d,src,role="audio.noise.program",
               detail={"steps":len(steps),"duration_ticks":c["ticks"]})
    pcm=noise_audio(d,row["region"]=="Europe",hz)
    if len(pcm):
        b.add("audio",key,"Ruído isolado · descritor "+cue["group"][-2:].upper(),wav(pcm),{**src,"noise_asset":item["id"]},
              extension="wav",role="audio.noise.preview",detail={"method":AUDITION})
    return item,pcm


def dmc_wave(i):
    with wave.open(str(ROOT/i["file"]),"rb") as w:
        native=np.frombuffer(w.readframes(w.getnframes()),"<i2").astype(float)/32768
        native_hz=w.getframerate()
    size=round(len(native)*RATE/native_hz)
    return native[np.minimum((np.arange(size)*native_hz/RATE).astype(int),len(native)-1)]-native[0]


def famicom_rhythm(b,notes,noises,phys,mem,hz):
    assert mem[0x8599:0x85a4]==bytes.fromhex("b1e04a4a4a4ac90cd00160")
    assert mem[0x85a8]==0xbd and mem[0x85b4:0x85c3]==bytes.fromhex("2021fdad9501c903d0e5a98c4cc385")
    tab=int.from_bytes(mem[0x85a9:0x85ab],"little")
    dmc_items=read(b.root/"index-amostras-dmc.json")["assets"]
    samples={a["details"]["request"]:(a,dmc_wave(a)) for a in dmc_items if a["role"]=="audio.sample.dmc"}
    for cue,c in notes:
        hits=[];scheduled={key:[] for key in ("noise","dmc")}
        for tick,pc,h,kind in c["events"]:
            if kind!="percussão":continue
            value=int(h,16);slot=value>>4
            assert b.raw[phys(pc)]==value
            ref={"tick":tick,"score_file":phys(pc),"trigger_hex":h,"slot":slot,"voices":[]}
            if slot==12:
                ref["rest"]=True;hits.append(ref);continue
            request=mem[tab+slot]
            ref.update(lookup_file=phys(tab+slot),requests=[request])
            if slot==3:
                ref["requests"].append(mem[0x85bf])
            where=round(tick*RATE/hz)
            for k in ref["requests"]:
                category="noise" if k<5 else "dmc"
                item,pcm=(noises if k<5 else samples)[k]
                history=scheduled[category]
                accepted=True
                if history:
                    last,prior,oldpcm=history[-1]
                    if last+len(oldpcm)>where:
                        if category=="noise" and k<prior:accepted=False
                        else:history[-1]=(last,prior,oldpcm[:where-last])
                if accepted:history.append((where,k,pcm))
                ref["voices"].append({"asset":item["id"],"voice":category,"plays_in_isolation":accepted})
            hits.append(ref)
        src={**cue["source"],"score_asset":cue["id"],"instrument_table_file":phys(tab),
             "double_trigger_file":phys(0x85b4),"rest_check_file":phys(0x859f)}
        key=cue["group"]
        s=b.add("ritmos",key,"Percussão do descritor "+key[-2:].upper(),
                {"events":hits,"loop_ticks":c["loop"],"ticks":c["ticks"],"ticks_per_second":hz},src,
                role="audio.drum.sequence",detail={"steps":len(hits),"rest_steps":sum("rest" in h for h in hits)})
        events=[e for h in scheduled.values() for e in h]
        if not events:continue
        n=max(t+len(pcm) for t,_,pcm in events);signal=np.zeros(n,float)
        for t,_,pcm in events:signal[t:t+len(pcm)]+=pcm
        b.add("audio",key+"-percussao","Percussão isolada · descritor "+key[-2:].upper(),
              wav(signal,0.8/max(1,np.max(np.abs(signal)))),{**src,"rhythm_asset":s["id"]},extension="wav",
              role="audio.drum.stem",detail={"method":"Ataques nas posições da pauta. Ruído e amostras DMC usam as duas vozes do cartucho, com o canal inicialmente livre."})


def run(row):
    b=AssetBook(row,"percussao");img,m=layout(row);mem=bytes(32768)+img
    phys=lambda cpu:m["source_offsets"][(cpu-0x8000)//8192]+(cpu&8191)
    g2=row["game"]=="gradius2";noises={};notes=[]
    hz=50 if row["region"]=="Europe" else 60
    a=read(b.root/"index-audio.json")["assets"]
    for cue in a:
        if cue["category"]!="partituras":continue
        song=read(ROOT/cue["file"]);c=song["channels"][0]
        if c["channel"]==(5 if g2 else 3) and c.get("events"):
            noises[song["request_or_descriptor"]]=decode_noise(row,b,cue,c,phys,hz)
        if g2 and c["channel"]==3:notes.append((cue,c))
    if g2:famicom_rhythm(b,notes,noises,phys,mem,hz)
    b.finish()


if __name__=="__main__":
    for row in corpus():
        if row["platform"]=="NES" and (len(sys.argv)==1 or sys.argv[1] in row["id"]):
            run(row)

