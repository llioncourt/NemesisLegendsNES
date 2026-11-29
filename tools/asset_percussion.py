"""Percussão das partituras MSX. Os ponteiros, eventos, durações e parâmetros saem do cartucho."""
import io
import sys
import wave
from collections import Counter
from functools import lru_cache

import numpy as np
from asset_rom import AssetBook, ROOT, corpus, read, msx_source

# (instrução LD HL,nn, quantidade de palavras da tabela)
TABLES = {
    "gradius2": [(0x6ab1,10)],
    "salamander": [(0x6b3c,10)],
    "nemesis3": [(0x65bc,10),(0x65c0,10),(0x65d1,12),(0x65d5,12),(0x65e6,12),(0x65ea,12)],
}
RATE = 22050
TICK_HZ = 60
CLOCK = 1789772.5
RENDER = ("Audição isolada dos parâmetros do golpe a 60 ticks/s. Tom, ruído e envelope calculados "
          "com fases iniciais fixas e níveis de ganho nominais. A mistura da música usa recursos compartilhados do PSG.")


def program(raw, offset, cpu):
    i = offset
    tick = 0
    mode = None
    wait = tone = noise = shape = envelope_period = None
    envelope_on = False
    envelope_tick = None
    steps = []
    controls = []
    while i-offset < 512:
        start = i
        op = raw[i]
        i += 1
        if op == 255:
            return {"cpu":cpu,"ticks":tick,"commands":controls,"steps":steps,"end_file":i-1},raw[offset:i]
        if 0xe1 <= op <= 0xe3:
            mode = op & 3
            wait = raw[i] or 256
            i += 1
            envelope_on = False
        elif op == 0xe4:
            noise = raw[i] & 31
            i += 1
        elif op == 0xe5:
            shape = raw[i] & 15
            envelope_period = int.from_bytes(raw[i+1:i+3],"big")
            envelope_tick = tick
            envelope_on = True
            i += 3
        elif op == 0xe8:
            envelope_on = False
        elif op < 0xd0:
            assert mode in (1,2,3) and wait is not None
            if mode & 2:
                tone = ((op & 15) << 8) | raw[i]
                i += 1
                level = op >> 4
            else:
                level = op & 15
            steps.append({"tick":tick,"duration":wait,"file_offset":start,"bytes":raw[start:i].hex(),
                          "tone":bool(mode&2),"noise":bool(mode&1),"tone_period":tone,"noise_period":noise,
                          "volume_nibble":level,"driver_level_psg":(16 if envelope_on else level)+2,
                          "envelope_enabled":envelope_on,"envelope_shape":shape,"envelope_period":envelope_period,
                          "envelope_start_tick":envelope_tick})
            tick += wait
            continue
        else:
            raise ValueError(("comando de percussão",hex(cpu+i-offset-1),hex(op)))
        controls.append({"tick":tick,"file_offset":start,"bytes":raw[start:i].hex()})
    raise ValueError(("golpe sem final",hex(cpu)))


def envelope(phase, shape):
    frac = phase % 16
    attack = bool(shape & 4)
    ramp = frac if attack else 15-frac
    if not shape & 8:
        return np.where(phase < 16, ramp, 0)
    if shape & 1:
        end = 15 if attack ^ bool(shape & 2) else 0
        return np.where(phase < 16, ramp, end)
    return np.where(((phase//16)%2 != 0) & bool(shape&2), 15-ramp, ramp)


@lru_cache(maxsize=1)
def noise_bits():
    values = np.empty(131071,np.uint8)
    reg = 131071
    for i in range(len(values)):
        values[i] = reg & 1
        reg = (reg >> 1) | (((reg ^ (reg >> 3)) & 1) << 16)
    assert reg == 131071
    return values


def sound(data):
    pcm = np.zeros(round(data["ticks"] * RATE / TICK_HZ),np.float64)
    tone_phase = noise_phase = 0.0
    for e in data["steps"]:
        a = round(e["tick"]*RATE/TICK_HZ)
        z = round((e["tick"]+e["duration"])*RATE/TICK_HZ)
        t = np.arange(z-a)/RATE
        gate = np.ones(len(t),bool)
        if e["tone"]:
            hz = CLOCK/(16*max(1,e["tone_period"]))
            gate &= (tone_phase+t*hz)%1 < 0.5
            tone_phase = (tone_phase+len(t)*hz/RATE)%1
        if e["noise"]:
            if e["noise_period"] is None:
                raise ValueError("frequência de ruído herdada")
            hz = CLOCK/(16*max(1,e["noise_period"]))
            gate &= noise_bits()[np.floor(noise_phase+t*hz).astype(int)%131071] != 0
            noise_phase = (noise_phase+len(t)*hz/RATE)%131071
        if e["envelope_enabled"]:
            env_time = t + (e["tick"]-e["envelope_start_tick"])/TICK_HZ
            phase = np.floor(env_time*CLOCK/(16*max(1,e["envelope_period"]))).astype(int)
            level = envelope(phase,e["envelope_shape"])
        else:
            level = min(e["driver_level_psg"],15)
        gain = np.where(level>0,10.0**((level-15)*1.5/20),0)
        pcm[a:z] = (gate.astype(float)*2-1)*gain
    return pcm


def wav(pcm,scale=0.7):
    out=io.BytesIO()
    with wave.open(out,"wb") as w:
        w.setparams((1,2,RATE,0,"NONE",""))
        w.writeframes(np.rint(np.clip(pcm*scale,-1,1)*32767).astype("<i2").tobytes())
    return out.getvalue()


def run(row):
    b=AssetBook(row,"percussao");game=row["game"];raw=b.raw
    bank=10 if game=="nemesis3" else 4
    def physical(cpu):
        assert 0x6000<=cpu<0x8000
        return bank*8192 + cpu-0x6000
    def word(cpu):
        o=physical(cpu)
        return int.from_bytes(raw[o:o+2],"little")
    tables=[]
    for instruction,count in TABLES[game]:
        assert raw[physical(instruction)]==0x21
        address=word(instruction+1)
        pointers=[word(address+2*k) for k in range(count)]
        tables.append({"instruction":msx_source(bank,instruction,3),"address":address,
                       "source":msx_source(bank,address,count*2),"targets":pointers})
    book_sources = {a["id"]:a for a in read(b.root/"index-audio.json")["assets"] if a["category"]=="partituras"}
    cues = {}
    used = Counter()
    for aid,asset in book_sources.items():
        score=read(ROOT/asset["file"]);banks=asset["source"]["bank_6000_8000_a000"]
        hits=[]
        for c in score["channels"]:
            mode=octave=0
            current=None
            for tick,addr,h in c["original_events_tick_cpu_bytes"]:
                buf=bytes.fromhex(h);op=buf[0]
                if op==0xfe:mode=buf[1]
                elif 0xd0<=op<=0xd5:octave=op-0xd0
                if op>=0xd0:continue
                if current is not None:
                    current["gate_ticks"]=tick-current["tick"]
                    current=None
                if not mode&28 or mode&3:continue
                idx=op>>4
                sel=(0 if mode&4 else 2 if mode&8 else 4) + (octave==1) if game=="nemesis3" else 0
                table=tables[sel]
                pointer=table["address"]+2*idx
                target=word(pointer)
                frm=banks[(addr-0x6000)//8192]*8192+(addr&8191)
                assert raw[frm:frm+len(buf)]==buf
                current={"tick":tick,"channel":c["channel"],"score_file":frm,"score_cpu":addr,"trigger_hex":h,
                         "mode":mode,"octave":octave,"slot":idx,"table":table["address"],"pointer_file":physical(pointer),
                         "target_cpu":target,"gate_ticks":0,"within_table":idx<len(table["targets"])}
                if current["within_table"]:used[target]+=1
                hits.append(current)
            if current is not None:current["gate_ticks"]=c["ticks"]-current["tick"]
        if hits:cues[aid]=(asset,score,sorted(hits,key=lambda e:(e["tick"],e["channel"])))
    origins=sorted(set(tables[0]["targets"])|set(used))
    by_addr={}
    for addr in origins:
        seq,data=program(raw,physical(addr),addr)
        src=msx_source(bank,addr,len(data))
        src["table_words"]=[physical(t["address"]+2*j) for t in tables for j,p in enumerate(t["targets"]) if p==addr]
        src["table_words"]=sorted(set(src["table_words"]))
        label=f"Golpe de percussão ${addr:04X}"
        key=f"golpe-{addr:04x}"
        binary=b.add("percussao-original",key,label+" · bytes",data,src,role="audio.drum.raw")
        src={**src,"raw_asset":binary["id"]}
        decoded=b.add("percussao",key,label+" · parâmetros por tick",seq,src,role="audio.drum.score",
                      detail={"steps":len(seq["steps"]),"duration_ticks":seq["ticks"],"occurrences":used[addr]})
        audio=sound(seq)
        by_addr[addr]=(decoded["id"],audio)
        if len(audio):
            b.add("audio",key,label+" · audição isolada",wav(audio),src,extension="wav",role="audio.drum.preview",detail={"method":RENDER})
    b.add("percussao","tabelas","Seletores de percussão",{"tables":tables,"decoded_scripts":origins,
          "usage_in_extracted_scores":dict(sorted(used.items()))},{"source_instructions":[t["instruction"] for t in tables]},
          role="audio.drum.tables")
    for aid,(asset,score,hits) in cues.items():
        key=asset["group"]
        for h in hits:
            if h["within_table"]:h["drum_asset"]=by_addr[h["target_cpu"]][0]
        src={"score_asset":aid,"channel_banks":asset["source"]["bank_6000_8000_a000"],"header_file":asset["source"]["header_file"]}
        score_obj=b.add("ritmos",key,"Percussão do pedido "+key[-2:].upper(),{"events":hits,"request":score["request_or_descriptor"],
                        "loops_by_channel":{c["channel"]:c["loop_ticks"] for c in score["channels"]}},src,role="audio.drum.sequence",
                        detail={"events":len(hits),"resolved":sum(h["within_table"] for h in hits)})
        heard=[h for h in hits if h["within_table"] and h["channel"]<3 and h["gate_ticks"]>0]
        if not heard:continue
        taps=[]
        for h in heard:
            origin=round(h["tick"]*RATE/TICK_HZ)
            stop=round((h["tick"]+h["gate_ticks"])*RATE/TICK_HZ)-origin
            clip=by_addr[h["target_cpu"]][1][:stop]
            if len(clip):taps.append((origin,clip))
        if not taps:continue
        stem=np.zeros(max(s+len(c) for s,c in taps))
        for s,clip in taps:stem[s:s+len(clip)]+=clip
        b.add("audio",key+"-percussao","Percussão isolada do PSG · pedido "+key[-2:].upper(),wav(stem,0.8/max(1,np.max(np.abs(stem)))),
              {**src,"rhythm_asset":score_obj["id"]},extension="wav",role="audio.drum.stem",
              detail={"method":RENDER,"psg_hits_mixed":len(taps),"scc_triggers":sum(h["channel"]>=3 for h in hits),
                      "out_of_table":sum(not h["within_table"] for h in hits)})
    b.finish()


if __name__=="__main__":
    for row in corpus():
        if row["platform"]=="MSX" and row["game"] in TABLES and (len(sys.argv)==1 or sys.argv[1] in row["id"]):
            run(row)

