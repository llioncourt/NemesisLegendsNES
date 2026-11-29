"""Alinhamento de eventos no espaço de jogo e busca contextual de texto entre plataformas."""
from collections import defaultdict
import unicodedata
import re
from difflib import SequenceMatcher
import numpy as np
from common import *

def normalized(t):return " ".join(re.findall("[A-Z0-9]+",unicodedata.normalize("NFKD",t.upper())))
def main():
    ev={"MSX":[],"NES":[]};texts={"MSX":[],"NES":[]};bridges={};out=ROOT/"Comparacao"
    for r in corpus():
        b=base(r);rid=r["id"];pl=r["platform"];d=b/"Stages/Maps"/rid/"index.json"
        dimensions={x["slot"]:x["dimensions_px"] for x in read(d)} if d.exists() else {}
        width={i:v[0] for i,v in dimensions.items()}
        if pl=="MSX":
            for f in sorted((b/"Stages/Spawns"/rid).glob("stage-*.json")):
                stage=read(f)
                for i,(typ,x,y,param,loop) in enumerate(stage["objects"]):
                    n=stage["stage"];ev[pl].append((f"{rid}:spawn:{n}:{i}",x/max(1,width[n]),y/192,1,typ,rel(f)))
            f=b/"Text/Original"/rid/"dialogue.json"
            if f.exists():
                decoded=b/"Text/Original"/rid/"japones/mensagens.json"
                readings={t["id"]:t["transcription"] for t in read(decoded)} if decoded.is_file() else {}
                official=b/"Text/Translations"/rid/"official-in-rom.json"
                if official.exists():
                    for row in read(official):
                        pair=row["paired_original_scripts"];english=readings.get(pair["en"])
                        if english and normalized(english):
                            bridges[pair["ja"]]={"paired_english_id":pair["en"],"official_english":english,"evidence":rel(official)}
                for t in read(f):
                    name=readings.get(t["id"],t["name"])
                    if t["id"] in bridges:name=bridges[t["id"]]["official_english"]
                    if name and len(normalized(name))>2:texts[pl].append((t["id"],name,t.get("language","und"),rel(decoded if t["id"] in readings else f)))
        else:
            f=b/"Stages/Spawns"/rid/"waves.json"
            if f.exists():
                for t in read(f)["events"]:
                    dims=dimensions[t["stage"]]
                    span=dims[1] if t.get("source_axis","X+")=="Y-" else dims[0]
                    ev[pl].append((t["id"],t["scroll_px"]/span,t["y"]/240 if "y" in t else None,t["count"],t["type"],rel(f)))
        f=b/"Text/Original"/rid/"screen-words.json"
        for t in read(f):texts[pl].append((t["id"],t["name"],"interface",rel(f)))
    events=[];strings=[]
    for left,right in (("MSX","NES"),("NES","MSX")):
        other=ev[right];x=np.array([r[1] for r in other]);y=np.array([r[2] if r[2] is not None else np.nan for r in other]);count=np.array([r[3] for r in other])
        for ident,at,yy,c,typ,src in ev[left]:
            cost=np.abs(x-at)+np.where(np.isnan(y) if yy is not None else True,.25,np.abs(y-(yy or 0))*.5)+np.minimum(np.abs(np.log2(1+count)-np.log2(1+c)),2)*.15
            cand=[]
            for ix in np.argsort(cost,kind="stable")[:4]:
                b=other[ix];cand.append({"id":b[0],"relative_scroll_difference":round(abs(b[1]-at),5),"relative_height_difference":None if yy is None or b[2] is None else round(abs(yy-b[2]),5),"members":[c,b[3]],"source":b[5]})
            events.append({"id":ident,"candidate_count_considered":len(other),"source":src,"candidates":cand,"classification":"UNCERTAIN"})
        for i,t,lang,src in texts[left]:
            q=normalized(t);words=set(q.split());vals=[]
            for j,u,lang2,f in texts[right]:
                z=normalized(u);w=set(z.split());char=SequenceMatcher(None,q,z,autojunk=False).ratio();lex=len(w&words)/max(1,len(words|w))
                vals.append((.45*char+.55*lex,j,round(char,3),round(lex,3),f))
            strings.append({"id":i,"language":lang,"source":src,"official_parallel_text":bridges.get(i),"compared":len(vals),"candidates":[{"id":j,"sequence_similarity":c,"lexical_overlap":l,"source":f,"official_parallel_text":bridges.get(j)} for _,j,c,l,f in sorted(vals,reverse=True)[:4]],"classification":"UNCERTAIN","scope":"Para cada fala japonesa com par oficial legível, a busca usa a entrada inglesa do mesmo cartucho. As demais entradas usam o texto legível diretamente. O resultado sugere candidatos para a mesma função narrativa."})
    dump(out/"ondas-candidatas.json",events);dump(out/"textos-candidatos.json",strings);print(len(events),len(strings))
if __name__=="__main__":main()
