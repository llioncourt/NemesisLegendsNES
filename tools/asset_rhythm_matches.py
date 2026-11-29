"""Alinha a bateria pelo trecho melódico lido nas duas ROMs e compara as posições dos ataques."""
from collections import defaultdict
from fractions import Fraction
from functools import lru_cache
import io
import wave
from common import ROOT, dump, read, write


def build(rows,items,index,melodic_relations,match):
    here=ROOT/"Comparacao"
    @lru_cache(None)
    def data(key):return read(ROOT/index[key]["file"])
    g2=next(r for r in rows.values() if r["game"]=="gradius2" and r["platform"]=="NES")
    prefix=g2["id"]+"/"
    groups={}
    for a in items:
        if a["rom"]!=g2["id"] or not a["group"].startswith("grupo-") or a["category"]!="midi":continue
        first=int(a["group"][-2:],16);n=len(a["source"]["descriptor_offsets"])
        drum=prefix+f"ritmos/som-{first+n-1:02x}"
        if drum in index:
            for j in range(first,first+n-1):groups[prefix+f"partituras/som-{j:02x}"]=drum
    comparisons={}
    best={}
    for m in list(melodic_relations):
        d=m["detail"];left,right=m["msx"],m["nes"]
        if "MSX_first_note" not in d or right not in groups:continue
        ldrum=left.replace("/partituras/","/ritmos/");rdrum=groups[right]
        if ldrum not in index:continue
        pair=(ldrum,rdrum)
        ln=data(left)["channels"][d["MSX_channel_index"]]["notes"]
        rn=data(right)["channels"][d["NES_channel_index"]]["notes"]
        i,j,n=d["MSX_first_note"],d["NES_first_note"],d["length"]
        a,b=ln[i][0],ln[i+n-1][1]
        c,z=rn[j][0],rn[j+n-1][1]
        key=(*pair,a,b,c,z)
        if key in comparisons and comparisons[key]["aligned_melodic_notes"]>=n:continue
        scale=Fraction(b-a,z-c)
        lr=[h for h in data(ldrum)["events"] if a<=h["tick"]<b and h["channel"]<3]
        rr=[h for h in data(rdrum)["events"] if c<=h["tick"]<z and not h.get("rest")]
        lset={h["tick"]-a for h in lr if h.get("drum_asset") and index[h["drum_asset"]]["details"]["steps"]}
        rset={Fraction(h["tick"]-c)*scale for h in rr if any(v["plays_in_isolation"] for v in h["voices"])}
        if not lset or not rset:continue
        both=lset&rset;total=lset|rset
        x={"MSX":ldrum,"NES":rdrum,"melodic_scores":[left,right],"aligned_melodic_notes":n,
           "melody_channels":[d["MSX_channel_index"],d["NES_channel_index"]],"first_notes":[i,j],
           "MSX_tick_range":[a,b],"NES_tick_range":[c,z],"NES_tick_in_MSX_units":str(scale),
           "MSX_onsets":sorted(lset),"NES_onsets_in_MSX_units":[str(k) for k in sorted(rset)],
           "onsets_both":len(both),"MSX_only":len(lset-rset),"NES_only":len(rset-lset),
           "union":len(total),"unknown_MSX":sum(not h["within_table"] for h in lr)}
        comparisons[key]=x
        rank=n,len(both),Fraction(len(both),len(total))
        if pair not in best or rank>best[pair][0]:best[pair]=(rank,x)
    matches=[]
    for pair,(_,x) in sorted(best.items()):
        if x["unknown_MSX"] or x["aligned_melodic_notes"]<64 or x["onsets_both"]<32 or 4*x["onsets_both"]<3*x["union"]:continue
        identical=x["MSX_only"]+x["NES_only"]==0
        n=x["aligned_melodic_notes"];both=x["onsets_both"]
        why=(f"As duas pautas têm um trecho de {n} notas com os mesmos intervalos e durações proporcionais. "
             f"Alinhada a primeira nota, {both} ataques de percussão caem no mesmo instante. "
             f"{x['MSX_only']} posições aparecem só no MSX e {x['NES_only']} só no Famicom. "
             "Ataques simultâneos dentro de cada cartucho contam uma vez.")
        match(index[pair[0]],index[pair[1]],"Ritmo de percussão · "+str(n)+" notas de referência",
              "EXACT" if identical else "PARTIAL","alta para a posição dos ataques",why,
              {**x,"scope":"posições dos ataques durante o trecho melódico, reunindo ruído e DMC no Famicom e a bateria do PSG no MSX"})
        matches.append(x)
    example=next((x for x in matches if "msx-salamander-" in x["MSX"] and x["aligned_melodic_notes"]>=192),None)
    if example:
        for platform,field in (("MSX","MSX_tick_range"),("NES","NES_tick_range")):
            name=example[platform].replace("/ritmos/","/audio/")+"-percussao"
            with wave.open(str(ROOT/index[name]["file"]),"rb") as source:
                a,b=example[field];hz=source.getframerate();rate=60
                lo,hi=(round(t*hz/rate) for t in (a,b))
                samples=source.readframes(source.getnframes())
            audio=samples[2*lo:2*hi].ljust(2*(hi-lo),bytes(1))
            buf=io.BytesIO()
            with wave.open(buf,"wb") as out:
                out.setparams((1,2,hz,0,"NONE",""));out.writeframes(audio)
            write(here/("ritmo-192-notas-"+platform.lower()+".wav"),buf.getvalue())
    dump(here/"comparacao-percussao.json",{"scope":"ataques em trechos alinhados pelas partituras nativas",
         "measured_segments":list(comparisons.values()),"classified_pairs":matches,"example":example})

