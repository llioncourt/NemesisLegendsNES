"""Confere os programas de percussão contra a ROM e alinha as duas pautas sem usar os extratores."""
import wave
from fractions import Fraction
from common import ROOT, base, corpus, dump, read


def check_msx(raw, assets):
    programs={};hits=unknown=0
    for a in assets:
        if a["role"]!="audio.drum.score":continue
        s=read(ROOT/a["file"]);o=a["source"]["file_offset"];rows=s["commands"]+s["steps"]
        blocks=sorted((x["file_offset"],bytes.fromhex(x["bytes"])) for x in rows)
        length=a["source"]["length"]
        assert b"".join(b for _,b in blocks)+bytes([255])==raw[o:o+length]
        pos=o
        for offset,data in blocks:
            assert pos==offset and raw[pos:pos+len(data)]==data
            pos+=len(data)
        assert pos==s["end_file"]
        raw_item=next(i for i in assets if i["id"]==a["source"]["raw_asset"])
        assert (ROOT/raw_item["file"]).read_bytes()==raw[o:o+length]
        tick=0
        for k in s["steps"]:
            assert k["tick"]==tick
            d=bytes.fromhex(k["bytes"])
            assert (d[0]>>4 if len(d)==2 else d[0]&15)==k["volume_nibble"]
            if len(d)==2:assert ((d[0]&15)*256+d[1])==k["tone_period"]
            latest=next(c for c in reversed(s["commands"]) if c["file_offset"]<k["file_offset"] and 225<=raw[c["file_offset"]]<=227)
            h=latest["file_offset"]
            assert k["duration"]==(raw[h+1] or 256)
            assert (2*int(k["tone"])+int(k["noise"]))==raw[h]&3
            tick+=k["duration"]
        assert tick==s["ticks"]
        programs[s["cpu"]]=a
    for a in assets:
        if a["role"]!="audio.drum.sequence":continue
        for h in read(ROOT/a["file"])["events"]:
            hits+=1;n=h["score_file"];p=h["pointer_file"];target=int.from_bytes(raw[p:p+2],"little")
            assert h["slot"]==raw[n]>>4 and target==h["target_cpu"] and h["gate_ticks"]>=0
            if "drum_asset" in h:
                assert h["within_table"] and h["drum_asset"]==programs[target]["id"]
                assert p in programs[target]["source"]["table_words"]
            else:unknown+=1;assert not h["within_table"]
    return {"scripts":len(programs),"triggers":hits,"unresolved":unknown,
            "rhythms":sum(a["role"]=="audio.drum.sequence" for a in assets)}


def check_nes(raw,assets):
    count=notes=rhythms=0;noise_cells=0;drum_refs=set()
    for a in assets:
        if a["role"]=="audio.noise.program":
            s=read(ROOT/a["file"]);n=a["source"]["descriptor_offset"]
            assert raw[n:n+3].hex()==a["source"]["descriptor_bytes"]
            j=0
            for e in s["steps"]:
                pos=e["file_offset"];b=bytes.fromhex(e["bytes"])
                assert raw[pos:pos+len(b)]==b
                assert e["duration"]>0 and e["tick"]==j
                assert e["short_mode"]==(e["period_register"]>=128) and e["timer_index"]==e["period_register"]%16
                if len(b)==1:assert e["period_register"]==b[0]%16 and e["volume_register"]%16==b[0]//16
                noise_cells+=1;j+=e["duration"]
            assert j==s["ticks"]
            count+=1
        elif a["role"]=="audio.drum.sequence":
            mus=read(ROOT/a["file"]);tab=a["source"]["instrument_table_file"]
            for h in mus["events"]:
                assert raw[h["score_file"]]>>4==h["slot"]
                if h.get("rest"):
                    assert h["slot"]==12
                    continue
                command=raw[tab+h["slot"]]
                assert h["requests"]==([command,140] if h["slot"]==3 else [command])
                for k,x in zip(h["requests"],h["voices"]):
                    assert x["voice"]==("dmc" if k>=136 else "noise")
                    expected=f"/audio/dmc-{k:02x}" if k>=136 else f"/ruidos/som-{k:02x}-ruido"
                    assert x["asset"].endswith(expected)
                    drum_refs.add(x["asset"])
                notes+=1
            rhythms+=1
    return {"noise_programs":count,"noise_steps":noise_cells,"drum_tracks":rhythms,"triggers":notes,"instruments_in_tracks":len(drum_refs)}


def run():
    out={};allitems={}
    for row in corpus():
        f=base(row)/"AssetsROM"/row["id"]
        idx=f/"index-percussao.json"
        if not idx.exists():continue
        raw=(ROOT/row["rom"]).read_bytes()
        assets=read(idx)["assets"]
        out[row["id"]]=(check_msx if row["platform"]=="MSX" else check_nes)(raw,assets)
        for a in assets:
            allitems[a["id"]]=a
            if a["file"].endswith(".wav"):
                with wave.open(str(ROOT/a["file"]),"rb") as w:
                    assert w.getframerate()==22050 and w.getsampwidth()==2 and w.getnchannels()==1 and w.getnframes()>0
    assert len(out)==12
    report=read(ROOT/"Comparacao/comparacao-percussao.json")
    for x in report["classified_pairs"]:
        ms=read(ROOT/allitems[x["MSX"]]["file"]);ns=read(ROOT/allitems[x["NES"]]["file"])
        a,b=x["MSX_tick_range"];c,d=x["NES_tick_range"]
        left={h["tick"]-a for h in ms["events"] if a<=h["tick"]<b and h["channel"]<3 and h.get("drum_asset") and allitems[h["drum_asset"]]["details"]["steps"]}
        right={Fraction(h["tick"]-c,d-c)*(b-a) for h in ns["events"] if c<=h["tick"]<d and any(z["plays_in_isolation"] for z in h["voices"])}
        assert [len(left&right),len(left-right),len(right-left)]==[x["onsets_both"],x["MSX_only"],x["NES_only"]]
    dump(ROOT/"Comparacao/verificacao-percussao.json",{"roms":out,"confirmed_pairs":len(report["classified_pairs"])})
    print("Percussão verificada",len(out),"cartuchos",flush=True)


if __name__=="__main__":run()

