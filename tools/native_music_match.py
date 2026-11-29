"""Correspondência de músicas dos drivers originais entre si e com o som de partidas gravadas."""
from collections import defaultdict
from functools import lru_cache
import json
import struct
from common import ROOT,base,corpus,dump,read,rel,sha
from motifs import compare,descriptors
from music import tonal

def main():
    store={};ids={};nodes={};live=defaultdict(list)
    def fingerprint(notes):
        key=sha(json.dumps(notes,separators=(",",":")).encode())
        if key not in store:store[key]=descriptors(notes)
        return key
    for r in corpus():
        b=base(r);rid=r["id"];msx=r["platform"]=="MSX";area=b/"Audio/Original"/rid
        paths=list(area.glob("cmd-*.json"))+list((b/"Audio/SFX"/rid).glob("cmd-*.json")) if msx else list((area/"comandos").glob("cmd-*.json"))
        for p in sorted(paths):
            v=read(p);evidence=p if msx else b/"Audio/Instruments"/rid/(p.stem+".json")
            key=fingerprint(v["notes_by_channel"] if msx else read(evidence)["notes_by_channel"]);ids[v["id"]]=key
            nodes[v["id"]]=(r,rel(evidence),v.get("name"),len(v.get("observed_requests",[])))
        if msx:continue
        val=b/"Validation"/rid
        for apu in sorted(p for p in val.glob("*/apu.bin") if p.parent.name=="partida" or p.parent.name.startswith(("stage-","continuous-"))):
            regs=list(struct.iter_unpack("<IHB",apu.read_bytes()))
            if not regs:continue
            frames=[[] for _ in range(1+regs[-1][0])]
            for f,a,v in regs:frames[f].append((a,v))
            notes,_=tonal(frames,50.007 if r["region"]=="Europe" else 60.099,"NES")
            live[rid].append((rel(apu),fingerprint(notes)))
    @lru_cache(maxsize=None)
    def check(a,b):
        return compare(store[a],store[b]) or {}
    validated={}
    for k,(rom,p,name,requests) in nodes.items():
        if rom["platform"]!="NES":continue
        hits=[]
        for tr,key in live[rom["id"]]:
            hit=check(ids[k],key)
            if hit.get("equal_intervals",0)>=12:hits.append(dict(hardware_trace=tr,**hit))
        hits.sort(key=lambda h:(h["equal_intervals"],h["rhythm_agreement"]),reverse=True)
        validated[k]={"native_id":k,"native_data":p,"cartridge_request_instances":requests,"best_gameplay_motif":hits[0] if hits else None}
    pairs=[];left=[k for k,n in nodes.items() if n[0]["platform"]=="MSX"]
    for k in sorted(left):
        for other,cert in validated.items():
            h=check(ids[k],ids[other])
            if h.get("equal_intervals",0)<9:continue
            row={"msx":k,"nes":other,"msx_data":nodes[k][1],"nes_data":nodes[other][1],"native_alignment":h,"nes_validation":cert,
                 "method":"Intervalos em notas sustentadas por pelo menos dois ticks, alinhamento local em canais independentes e comparação das durações entre ataques após normalização do andamento."}
            pairs.append(row)
    pairs.sort(key=lambda x:(x["msx"],-x["native_alignment"]["equal_intervals"],x["nes"]))
    out=ROOT/"Comparacao";dump(out/"musica-dos-cartuchos.json",{"msx_commands":len(left),"nes_commands":len(validated),"pairs_examined":len(left)*len(validated),"candidates":pairs})
    for r in corpus():
        if r["platform"]=="NES":dump(base(r)/"Validation"/r["id"]/"native-music-gameplay.json",[v for k,v in validated.items() if nodes[k][0]["id"]==r["id"]])
    art=[(p["msx"].split(":")[-1],p["nes"].split(":")[-1],p["native_alignment"]["equal_intervals"]) for p in pairs if p["native_alignment"]["equal_intervals"]>=50 and p["native_alignment"]["rhythm_agreement"]>=.85]
    print(len(left),len(validated),len(pairs),len(art),flush=True)
if __name__=="__main__":main()
