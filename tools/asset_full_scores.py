"""Equivalências de vozes completas e de pedidos musicais inteiros, das notas até o fim ou o retorno de loop."""
from collections import defaultdict
from fractions import Fraction
from functools import lru_cache
from html import escape
from itertools import permutations
from math import gcd
from common import ROOT, dump, read, write


def normalized(channel):
    notes=channel["notes"]
    if (channel["stop"] not in ("fim","loop") or channel.get("format")=="raw" or channel.get("dialect")=="period"
            or len(notes)<12 or len({note for _,_,note in notes})<5):
        return None
    loop=tuple(channel.get("loop") or channel.get("loop_ticks") or ())
    ticks=channel["ticks"]
    unit=gcd(ticks,*loop,*(t for start,end,_ in notes for t in (start,end))) or 1
    first=notes[0][2]
    key=(channel["stop"],ticks//unit,tuple(t//unit for t in loop),tuple((start//unit,end//unit,n-first) for start,end,n in notes))
    return key,first,unit


def verify(left,right):
    # Segunda comparação sem a chave normalizada, da primeira pausa à duração final.
    a,b=left["notes"],right["notes"]
    ratio=Fraction(right["ticks"],left["ticks"]);transpose=b[0][2]-a[0][2]
    assert len(a)==len(b) and all(x*ratio==u and y*ratio==v and k+transpose==n for (x,y,k),(u,v,n) in zip(a,b,strict=True))
    assert left["stop"]==right["stop"]
    loop=left.get("loop") or left.get("loop_ticks") or []
    end=right.get("loop") or right.get("loop_ticks") or []
    assert [ratio*t for t in loop]==list(end)
    return {"notes":len(a),"ticks_MSX":left["ticks"],"ticks_NES":right["ticks"],"ending":left["stop"],
            "loop_ticks_MSX":list(loop),"loop_ticks_NES":list(end),"transpose_NES_minus_MSX":transpose,"NES_ticks_per_MSX_tick":str(ratio)}


def build(rows,items,index,match):
    @lru_cache(maxsize=None)
    def score(key):return read(ROOT/index[key]["file"])
    named={}
    for menu in (m for m in items if m["role"]=="audio.sound-test.program"):
        for entry in read(ROOT/menu["file"])["options"]:
            for channel in entry.get("scores",[]):
                named[channel]={"title":entry["native_name"],"request":entry["request"],"original_tiles":entry["tiles"],"program":menu["id"]}
    voices=defaultdict(lambda:defaultdict(list))
    for a in items:
        if a["category"]!="partituras":continue
        for ci,c in enumerate(score(a["id"])["channels"]):
            signature=normalized(c)
            if signature:voices[signature[0]][rows[a["rom"]]["platform"]].append((a["id"],ci))
    voice_pairs=[]
    for platforms in voices.values():
        if len(platforms)!=2:continue
        grouped=defaultdict(list)
        for key,i in platforms["MSX"]:grouped[index[key]["rom"]].append((key,i))
        for lefts in grouped.values():
            # Um ponteiro de voz do MSX pode ser alcançado por mais de um pedido de som consecutivo.
            lefts.sort(key=lambda v:(v[1],v[0]))
            key,ci=lefts[0];a=index[key]
            for nkey,ni in platforms["NES"]:
                b=index[nkey];test=verify(score(key)["channels"][ci],score(nkey)["channels"][ni])
                for alias,j in lefts[1:]:assert verify(score(alias)["channels"][j],score(nkey)["channels"][ni])==test
                more={"scope":"uma voz tonal inteira","MSX_channel_index":ci,"NES_channel_index":ni,"msx_aliases":[x for x,j in lefts[1:]],
                      "MSX_alias_voice_indices":[[x,j] for x,j in lefts[1:]],**test}
                display="Voz musical completa · "+str(test["notes"])+" notas"
                if nkey in named:
                    more["native_sound_test"]=named[nkey];display+=" · "+named[nkey]["title"]
                match(a,b,display,"ADAPTED","alta para a voz",
                      f'A voz inteira tem {test["notes"]} notas. Coincidem os ataques, as solturas, as pausas e a terminação após ajustar a altura e a unidade de tempo.',more)
                voice_pairs.append({"MSX":key,"NES":nkey,**more})
    # Agrupe somente pelos descritores que o próprio carregador do NES lê juntos. No MSX o pedido já contém os canais.
    groups=defaultdict(list)
    for a in items:
        if rows[a["rom"]]["platform"]!="NES" or a["category"]!="midi" or not a["group"].startswith("grupo-"):continue
        base=int(a["group"][6:],16);keys=[a["rom"]+f"/partituras/som-{base+j:02x}" for j in range(len(a["source"]["descriptor_offsets"]))]
        tracks=[score(k)["channels"][0] for k in keys]
        signatures=[normalized(ch) for ch in tracks]
        if len(tracks)<2 or any(s is None for s in signatures):continue
        groups[tuple(sorted(s[0] for s in signatures))].append((a,keys,tracks,signatures))
    results=[]
    for a in items:
        if rows[a["rom"]]["platform"]!="MSX" or a["category"]!="partituras":continue
        tracks=score(a["id"])["channels"];sigs=[normalized(c) for c in tracks]
        if len(tracks)<2 or any(s is None for s in sigs):continue
        candidates=groups.get(tuple(sorted(s[0] for s in sigs)),[])
        for nes,keys,other,norm in candidates:
            for mapping in permutations(range(len(tracks))):
                if any(s[0]!=norm[j][0] for s,j in zip(sigs,mapping)):continue
                evidence=[verify(c,other[j]) for c,j in zip(tracks,mapping)]
                if len({(z["transpose_NES_minus_MSX"],z["NES_ticks_per_MSX_tick"]) for z in evidence})!=1:continue
                left=a["id"].replace("/partituras/","/midi/")
                lvoice=a["id"];rq=nes["source"]["request"]
                total=sum(e["notes"] for e in evidence);data={"scope":"partitura tonal inteira de todos os canais do pedido",
                    "MSX_score":lvoice,"NES_channel_scores":[keys[j] for j in mapping],"MSX_midi":left,"NES_midi":nes["id"],
                    "MSX_request":score(lvoice)["request_or_descriptor"],"NES_request":rq,"voices":evidence,
                    "NES_channel_order":list(mapping),"total_notes":total,
                    "tempo_hz":[score(lvoice)["nominal_ticks_per_second"],score(keys[0])["nominal_ticks_per_second"]],
                    "audio":[left.replace("/midi/","/audio/"),nes["id"].replace("/midi/","/audio/")],
                    "source_descriptors":[a["source"],nes["source"]],"msx_aliases":[lvoice],"nes_aliases":[keys[j] for j in mapping]}
                match(index[left],nes,"Gradius · partitura completa de "+str(total)+" notas","ADAPTED","alta para a partitura completa",
                      f'As {total} notas das {len(evidence)} vozes mantêm a harmonia, os ataques, as durações, as pausas e o término. Uma transposição comum explica as diferenças de altura. A instrumentação depende da plataforma.',data)
                results.append(data);break
    output=ROOT/"Comparacao"
    dump(output/"partituras-completas.json",{"scores":results,"voices":voice_pairs})
    def href(key,name):return '<a href="../'+escape(index[key]["file"],quote=True)+'">'+escape(name)+'</a>'
    doc=['<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Partituras de MSX e NES</title><style>body{font:17px/1.55 system-ui;max-width:950px;margin:auto;padding:2rem;color:#f0f3f7;background:#151b24}a{color:#a2dfff}audio{max-width:100%;vertical-align:middle}td,th{padding:.35rem .6rem;text-align:left}table{border-collapse:collapse}tr{border-bottom:1px solid #374455}</style><main><p><a href="assets-da-rom.html">Inventário das ROMs</a></p><h1>Partituras completas de Gradius</h1>']
    shown=set()
    for d in results:
        if d["MSX_midi"] in shown:continue
        shown.add(d["MSX_midi"]);group=[e for e in results if e["MSX_midi"]==d["MSX_midi"]]
        ms=index[d["MSX_midi"]];doc.append(f'<h2>Pedido ${d["MSX_request"]:02X} no MSX e ${d["NES_request"]:02X} no NES</h2><p>As três vozes têm '+', '.join(str(z["notes"]) for z in d["voices"])+' notas. Os ataques, as pausas, a harmonia e o final coincidem. Os controles reproduzem a transcrição tonal dos cartuchos.</p><table><tr><th>Cartucho</th><th>Partitura e áudio</th></tr>')
        for rid,midi,audio in [(ms["rom"],d["MSX_midi"],d["audio"][0])]+[(index[x["NES_midi"]]["rom"],x["NES_midi"],x["audio"][1]) for x in group]:
            doc.append('<tr><td>'+escape(rows[rid]["name"])+' · '+rows[rid]["platform"]+'</td><td>'+href(midi,"MIDI")+' <audio controls preload="none" src="../'+index[audio]["file"]+'"></audio></td></tr>')
        doc.append('</table><details><summary>Notas, relógio e transposição por edição</summary><ul>')
        for e in group:
            rev=rows[index[e["NES_midi"]]["rom"]]["name"];v=e["voices"][0]
            doc.append('<li>'+escape(rev)+f' · {v["ticks_NES"]} ticks a {e["tempo_hz"][1]} Hz · diferença de altura NES − MSX de {v["transpose_NES_minus_MSX"]} semitom(ns). '+', '.join(href(k,"voz "+str(i+1)) for i,k in enumerate(e["NES_channel_scores"]))+'</li>')
        doc.append('</ul></details>')
    doc.append('<h2>Vozes inteiras encontradas nos dois sistemas</h2><table><tr><th>Cartucho MSX</th><th>Cartucho NES</th><th>Notas</th><th>Terminação</th></tr>')
    for e in voice_pairs:
        a,b=index[e["MSX"]],index[e["NES"]]
        doc.append('<tr><td>'+href(a["id"],rows[a["rom"]]["name"]+' · '+a["id"].split('/')[-1]+' · voz '+str(e["MSX_channel_index"]+1))+'</td><td>'+href(b["id"],rows[b["rom"]]["name"]+' · '+b["id"].split('/')[-1])+'</td><td>'+str(e["notes"])+'</td><td>'+('volta ao início do ciclo' if e["ending"]=="loop" else 'fim')+'</td></tr>')
    write(output/"partituras-completas.html","".join(doc)+'</table><p><a href="partituras-completas.json">Comparações por canal e ponteiros</a></p></main></html>')

