"""Correspondência de melodias independente de tonalidade, andamento fixo e nome da faixa."""
from collections import Counter,defaultdict
from difflib import SequenceMatcher
import math
import struct
from common import *
from music import tonal
from nes_music import HOME

def descriptors(channels):
    out=[]
    for c,sequence in enumerate(channels):
        notes=[(a,p) for a,z,p in sequence if z-a>=2 and 18<p<116]
        if len(notes)<8:continue
        intervals=[q[1]-p[1] for p,q in zip(notes,notes[1:])]
        grams={}
        for k in (5,9):
            grams[k]={tuple(intervals[i:i+k]) for i in range(len(intervals)-k+1) if len(set(intervals[i:i+k]))>=3}
        out.append((c,notes,intervals,grams))
    return out

def coarse(a,b):
    scores=[]
    for i,x in enumerate(a):
        for j,y in enumerate(b):
            n5=len(x[3][5]&y[3][5]);n9=len(x[3][9]&y[3][9])
            if n5:scores.append((n9*3+n5,n5,n9,i,j))
    return sorted(scores,reverse=True)

def local(x,y):
    # Sementes de nove intervalos. Expandir sinais idênticos e verificar ritmo
    # pelos intervalos entre ataques, com escala calculada para o par.
    left,right=x[2],y[2]
    inds=defaultdict(list)
    for i in range(len(left)-8):
        k=tuple(left[i:i+9])
        if len(set(k))>=3 and len(inds[k])<4:inds[k].append(i)
    longest=(0,0,0)
    for j in range(len(right)-8):
        for i in inds.get(tuple(right[j:j+9]),()):
            if i and j and left[i-1]==right[j-1]:continue
            n=9
            while i+n<len(left) and j+n<len(right) and left[i+n]==right[j+n]:n+=1
            if n>longest[0]:longest=n,i,j
    n,i,j=longest
    if not n:return {"equal_intervals":0}
    ax=x[1][i:i+n+1];ay=y[1][j:j+n+1];rat=sorted((q[0]-p[0])/(s[0]-r[0]) for p,q,r,s in zip(ax,ax[1:],ay,ay[1:]) if s[0]>r[0])
    scale=rat[len(rat)//2];agree=sum(abs(math.log2(t/scale))<.27 for t in rat)/len(rat)
    return {"equal_intervals":n,"distinct_intervals":len(set(left[i:i+n])),"rhythm_agreement":round(agree,4),"frame_duration_ratio":round(scale,4),"key_difference_semitones":int(ay[0][1]-ax[0][1]),"channels":[x[0],y[0]],"left_frames":[ax[0][0],ax[-1][0]],"right_frames":[ay[0][0],ay[-1][0]]}

def compare(a,b):
    candidates=coarse(a,b)
    if not candidates:return None
    best={}
    for score,n5,n9,i,j in candidates[:3]:
        if not n9:continue
        t=local(a[i],b[j]);t.update(shared_distinct_5grams=n5,shared_distinct_9grams=n9)
        if t["equal_intervals"]>best.get("equal_intervals",0):best=t
    return best or {"equal_intervals":0,"shared_distinct_5grams":candidates[0][1]}

def main():
    lib={};candidates=[]
    for path in sorted(HOME.glob("*/tracks/*.json")):
        m=read(path);lib[m["id"]]=(path,m["catalog"],descriptors(m["notes_by_channel"]),m["label"])
    for r in corpus():
        if r["platform"]!="MSX":continue
        tracks=list((base(r)/"Audio/Original"/r["id"]).glob("cmd-*.json"))+list((base(r)/"Audio/SFX"/r["id"]).glob("cmd-*.json"))
        for path in sorted(tracks):
            m=read(path);d=descriptors(m["notes_by_channel"]);hits=[]
            for k,(_,_,e,_) in lib.items():
                t=compare(d,e)
                if t:hits.append(dict(reference=k,**t))
            hits.sort(key=lambda t:(t["equal_intervals"],t["shared_distinct_5grams"]),reverse=True)
            candidates.append({"source":m["id"],"sequences_considered":len(lib),"hits":hits})
    dump(ROOT/"Comparacao/motivos-musicais.json",candidates)
    for r in corpus():
        if r["platform"]!="NES":continue
        traces=[];pool={k:v for k,v in lib.items() if v[1]==r["game"] or (r["game"]=="salamander" and v[1].startswith("lifeforce"))}
        area=base(r)/"Validation"/r["id"]
        runs=list(area.glob("*/complete.json"))+list(area.glob("continuous-*/capture.json"))
        for marker in sorted(runs):
            if marker.parent.name!="partida" and not marker.parent.name.startswith(("stage-","continuous-")):continue
            p=marker.parent/"apu.bin";f=read(marker)["frames"];frames=[[] for _ in range(f+1)]
            for frame,a,v in struct.iter_unpack("<IHB",p.read_bytes()):frames[frame].append((a,v))
            notes,_=tonal(frames,50.007 if r["region"]=="Europe" else 60.099,"NES")
            d=descriptors(notes);hits=[]
            for k,(_,_,e,_) in pool.items():
                t=compare(d,e)
                if t and t["equal_intervals"]>=9:hits.append(dict(reference=k,**t))
            traces.append({"scenario":marker.parent.name,"source":rel(p),"hits":sorted(hits,key=lambda q:-q["equal_intervals"])})
        dump(base(r)/"Validation"/r["id"]/"audio-motifs.json",traces);print(r["id"],sum(len(x["hits"]) for x in traces),flush=True)
if __name__=="__main__":main()
