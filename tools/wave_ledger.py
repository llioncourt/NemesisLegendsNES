"""Reavalia todas as ocorrências com o disparo, os slots reais, o ensaio 6502 e as fontes MSX."""
from collections import Counter,defaultdict
import json
import numpy as np
from common import ROOT,base,corpus,dump,read,rel,sha,write
from terrain_trace import rows
from catalog import csvfile
from opening_formations import relations

def msx_pool(roms):
    idx=[]
    for r in roms:
        if r["platform"]!="MSX":continue
        d=base(r)/"Stages/Spawns"/r["id"]/"wave-index.json"
        for e in read(d)["events"]:idx.append(dict(e,rom_id=r["id"],source=rel(d)))
        if r["game"]=="salamander":
            for s in (1,2,6):
                f=base(r)/"Validation"/r["id"]/f"arena-entry-{s:02}"/"proof.json";v=read(f)
                obs=v["actual_openMSX"];w=obs[0]
                idx.append(dict(id=v["id"],stage=s,rom_id=r["id"],kind="arena",scroll=w["scroll"],scroll_px=w["scroll"]*8,type=v["native_gate_boss_leg"][1][1],
                           count=1,cross=None,axis="principal",live=obs,source=rel(f),trace=v["trace"]))
        if r["game"]=="nemesis3":
            f=base(r)/"Validation"/r["id"]/"solar-wave-entry.json";v=read(f);w=v["actual_openMSX"][0]
            idx.append(dict(id=v["id"],stage=1,rom_id=r["id"],kind="arena",scroll=w["scroll"],scroll_px=w["scroll"]*8,type=6,count=1,cross=None,axis="principal",live=v["actual_openMSX"],source=rel(f),trace=v["trace"]))
    return idx

def stage_links():
    stages=defaultdict(set)
    for link in read(ROOT/"Comparacao/fases-identificadas.json"):
        r,s=link["msx"].split(":stage:")
        for n in link["nes"]:
            rid,t=n.split(":stage:");stages[rid,int(t)].add((r,int(s)))
    return stages

def collect(roms):
    ledger=[]
    for r in roms:
        if r["platform"]!="NES":continue
        root=base(r);rid=r["id"];d=root/"Stages/Spawns"/rid
        f=d/"waves.json";evidence=d/"native-dispatch.json"
        command={x["id"]:x for x in read(evidence)["events"]}
        packed=read(f)["events"]
        for st in sorted(set(w["stage"] for w in packed)):
            second=root/"Validation"/rid/f"wave-oracle-{st:02}"/"validation.json"
            pressure={k["id"]:k for k in read(second)["events"]}
            capture=root/"Validation"/rid/f"wave-witness-{st:02}";tr=capture/"triggers.tsv";mc=capture/"members.tsv"
            a=rows(tr);b=rows(mc);seen=defaultdict(list);births=defaultdict(list)
            for no,v in enumerate(a,2):
                key=(int(v["prg"])+r["prg_start"],int(v["chunk"]));seen[key].append((int(v["seq"]),no,int(v["frame"])))
            for no,v in enumerate(b,2):births[int(v["seq"])].append((no,int(v["type"]),int(v["slot"]),int(v["x"]),int(v["y"])))
            for order,w in enumerate(k for k in packed if k["stage"]==st):
                off=w.get("rom_offset",w.get("offset"));n=command[w["id"]]
                hits=seen.get((off,w['chunk']),[])
                calls=[dict(frame=f,seq=i,trigger_line=line,member_lines=[b[0] for b in births[i]],types=[b[1] for b in births[i]],slot_xy=[list(b[2:]) for b in births[i]]) for i,line,f in hits]
                # A new record is announced before its own births. Match using a
                # single invocation at a time; never add two attempts together.
                full=any(len(v["types"])==w["count"] and sorted(v["types"])==sorted(k[1] for k in n["members"]) for v in calls)
                reach=bool(hits or w.get("first_observed_trigger_frame") is not None)
                cross=w.get("y") if "members" not in w else w["members"][0]["cross_position"]
                route=dict(id=w["id"],rom_id=rid,stage=st,order=order,scroll_px=w["scroll_px"],type=w["type"],count=w["count"],mode=w.get("mode","banked"),
                     cross=cross,axis=w.get("source_axis","X+"),chunk=w["chunk"],source=rel(f),rom_offset=off,record=w['record'],native_dispatch=rel(evidence),controlled_members=n["members"],
                     trigger_seen=reach,complete_in_route=full,route=calls,prior_trigger_frame=w.get("first_observed_trigger_frame"),trace=rel(tr),members_trace=rel(mc))
                digest=[r["game"],st,order,w["scroll_px"],w["record"],w["type"],w["count"],n["members"]]
                route.update(independent_cpu=rel(second),full_slots_births=pressure[w["id"]]["full_slots"])
                assert pressure[w["id"]]["free_slots"]==n["count"]
                route["regional_signature"]=sha(json.dumps(digest,separators=(",",":")).encode())[:24]
                ledger.append(route)
    return ledger

def rank(ledger,msx,stages):
    # Filter out the Nemesis 2 pickup/interactive-object list from enemy-wave
    # ranking. The same ROM's actual enemy dispatch tables are in the pool.
    pool=[v for v in msx if v["kind"]!="object_table"]
    def maxima(events):
        result=defaultdict(lambda:1)
        for v in events:result[v['rom_id'],v['stage']]=max(result[v['rom_id'],v['stage']],v['scroll_px'])
        return result
    mx=maxima(pool);nx=maxima(ledger)
    norm=np.asarray([v["scroll_px"]/mx[v["rom_id"],v["stage"]] for v in pool]);cross=np.asarray([np.nan if v["cross"] is None else v["cross"]/192 for v in pool]);size=np.asarray([v["count"] for v in pool])
    witnessed=np.asarray([bool(v["live"]) for v in pool])
    contexts={}
    for e in ledger:
        key=(e["rom_id"],e["stage"])
        if key not in contexts:contexts[key]=np.array([(v["rom_id"],v["stage"]) in stages[key] for v in pool],bool)
        context=contexts[key]
        position=e["scroll_px"]/nx[key];dist=np.abs(norm-position);size_diff=np.abs(np.log2(size+1)-np.log2(e["count"]+1))
        side=np.full(len(pool),.5) if e["cross"] is None else np.where(np.isnan(cross),.5,np.abs(cross-e["cross"]/240))
        # These scores are search ordering only, not a probability of identity.
        score=.47*context+.22*(1-np.minimum(1,dist))+.14*(1-np.minimum(1,side))+.12/(1+size_diff)+.05*witnessed
        choices=np.argsort(-score,kind="stable")[:4]
        e["candidates"]=[dict(id=pool[i]["id"],context=bool(context[i]),relative_progress_delta=round(float(dist[i]),5),relative_cross_delta=None if e["cross"] is None or pool[i]["cross"] is None else round(float(side[i]),5),members=[e["count"],int(size[i])],msx_slot=bool(witnessed[i]),rank_score=round(float(score[i]),5)) for i in choices]
        e["msx_records_compared"]=len(pool)
    return len(pool)

def inverse(ledger,msx,scenes,paired):
    pool=[v for v in msx if v["kind"]!="object_table"]
    upper=defaultdict(lambda:1)
    for e in ledger+pool:upper[e["rom_id"],e["stage"]]=max(upper[e["rom_id"],e["stage"]],e["scroll_px"])
    position=np.array([e["scroll_px"]/upper[e["rom_id"],e["stage"]] for e in ledger])
    height=np.array([np.nan if e["cross"] is None else e["cross"]/240 for e in ledger])
    size=np.array([e["count"] for e in ledger]);tested=np.array([e["complete_in_route"] for e in ledger])
    relation=defaultdict(set);classes=defaultdict(set)
    for pair in paired:
        for i in pair["msx"]:relation[i].update(pair["nes"]);classes[i].add(pair["classification"])
    ctx={};result=[]
    for v in pool:
        stage=v["rom_id"],v["stage"]
        if stage not in ctx:ctx[stage]=np.array([stage in scenes[e["rom_id"],e["stage"]] for e in ledger])
        dist=np.abs(position-v["scroll_px"]/upper[stage]);lateral=np.full(len(ledger),.5) if v["cross"] is None else np.where(np.isnan(height),.5,np.abs(height-v["cross"]/192))
        sz=np.abs(np.log2(size+1)-np.log2(v["count"]+1))
        score=.47*ctx[stage]+.22*(1-np.minimum(1,dist))+.14*(1-np.minimum(1,lateral))+.12/(1+sz)+.05*tested
        grouped={};order=np.argsort(-score,kind="stable")
        for ix in order:
            e=ledger[ix];key=e["regional_signature"]
            if key not in grouped and len(grouped)==4:continue
            group=grouped.setdefault(key,{"regional_signature":key,"rank_score":round(float(score[ix]),5),"context":bool(ctx[stage][ix]),"ids":[]})
            group["ids"].append(e["id"])
        ids=sorted(relation[v["id"]])
        result.append({"id":v["id"],"rom_id":v["rom_id"],"stage":v["stage"],"nes_records_compared":len(ledger),"classification":"ADAPTED" if "ADAPTED" in classes[v["id"]] else "PARTIAL" if ids else "UNCERTAIN",
                       "counterparts":ids,"candidates":list(grouped.values()),"source":v["source"],"trace":v["trace"]})
    return result

def main():
    roms=corpus();msx=msx_pool(roms);lt=stage_links();ledger=collect(roms)
    assert len(ledger)==6460 and len(set(v["id"] for v in ledger))==6460
    total=rank(ledger,msx,lt);paired=relations(ledger,msx,roms,lt)
    arena=read(ROOT/"Comparacao/ondas-das-arenas.json")
    for t in arena:
        if not t["qualified"]:continue
        s=t["stage"]
        paired.append(dict(msx=[t["msx"]],nes=[t["nes"]],stage_msx=s,stage_nes=s,rom_nes=t["rom_id"],classification=t["classification"],confidence=.97 if s==1 else .94,
                    evidence={"effect":t["differential_test"],"plate":t["plate"],"MSX":t["MSX_activation"],"bosses":[t["boss_MSX"],t["boss_NES"]]},
                    preserved="Entrada do chefe cerebral na primeira arena homóloga." if s==1 else "Ativação da parte articulada do encontro com o núcleo mecânico.",
                    changed="O NES dispara pelo registro da onda. O MSX usa o sinal de limite do scroll." if s==1 else "No NES, a criação dos segmentos e o corpo central têm controles separáveis.",
                    reason="Com o mesmo estado antes do gatilho, bloquear somente a alocação impede a entrada do chefe cerebral. O Z80 e o openMSX confirmam o gatilho da arena homóloga."
                       if s==1 else "Bloquear somente o registro retira os segmentos móveis. O núcleo continua visível em ambos os percursos. A relação cobre a parte articulada do encontro cuja entrada é controlada em conjunto no MSX."))
    g2=next(r for r in roms if r["platform"]=="NES" and r["game"]=="gradius2")
    solar=read(base(g2)/"Validation"/g2["id"]/"solar-wave/effect.json");assert solar["qualified"]
    paired.append(dict(msx=[solar["msx"]],nes=[solar["nes"]],stage_msx=1,stage_nes=1,rom_nes=g2["id"],classification="ADAPTED",confidence=.98,
                  evidence={"effect":solar["differential_test"],"plate":solar["plate"],"MSX":solar["MSX_activation"],"stages":"Comparacao/fases-identificadas.json"},
                  preserved="A ave de fogo entra no fim do campo solar nas duas plataformas.",changed="A ROM do NES usa um registro de formação e reserva um slot para o confronto.",
                  reason="O teste do NES suprime a alocação do tipo 3B no mesmo estado inicial e a ave desaparece nos quatro quadros tardios comparados. O log e a composição de caracteres do MSX mostram a entrada do chefe 06 antes do sinal de encerramento."))
    fortress=read(ROOT/"Comparacao/guarda-da-fortaleza.json");guard={v["nes"]:v for v in fortress}
    arena=arena+[solar]+fortress
    links={i:p for p in paired for i in p["nes"]};assert len(links)==sum(len(p["nes"]) for p in paired)
    out=ROOT/"Comparacao"
    for e in ledger:
        match=links.get(e["id"])
        e["classification"]=match["classification"] if match else "UNCERTAIN";e["counterparts"]=match["msx"] if match else []
        e["reason"]=match["reason"] if match else ("A fase possui contraparte. Faltam sinais distintivos para identificar esta formação entre os candidatos." if lt[e["rom_id"],e["stage"]] else "A busca avaliou as formações do MSX. A identidade da fase e do grupo segue aberta.")
        if e["id"] in guard:
            finding=guard[e["id"]];assert not match
            e.update(reason=finding["reason"],within_NES_role=finding["role"],counterfactual=finding["differential_test"])
    rev=inverse(ledger,msx,lt,paired)
    dump(out/"ondas-msx-para-nes.json",rev)
    csvfile(out/"ondas-msx-para-nes.csv",["id_msx","fase","classe","ids_nes","registros_nes_comparados","fonte"],[[v["id"],v["stage"],v["classification"]," ".join(v["counterparts"]),v["nes_records_compared"],v["source"]] for v in rev])
    dump(out/"ondas-relacoes.json",paired);dump(out/"ondas-por-registro.json",ledger)
    summary=dict(nes_records=len(ledger),distinct_regional_signatures=len({e["regional_signature"] for e in ledger}),msx_indexed_and_groups=total,msx_item_rows=len(msx)-total,inverse_counts=dict(Counter(v["classification"] for v in rev)),msx_comparisons=len(ledger)*total,
                 counts=dict(Counter(e["classification"] for e in ledger)),trigger_seen=sum(e["trigger_seen"] for e in ledger),route_trigger_with_new_trace=sum(bool(e["route"]) for e in ledger),
                 any_birth_in_route=sum(any(v["types"] for v in e["route"]) for e in ledger),complete_in_route=sum(e["complete_in_route"] for e in ledger),
                 native_allocations=sum(len(e["controlled_members"]) for e in ledger),native_records=len(ledger),blocked_records=sum(e["full_slots_births"]==0 for e in ledger),births_under_pressure=sum(e["full_slots_births"] for e in ledger),msx_births=sum(k["births"] for r in roms if r["platform"]=="MSX" for k in read(base(r)/"Stages/Spawns"/r["id"]/"wave-index.json")["routes"]),
                 generator_windows=sum(len(read(p)["windows"]) for p in (ROOT/"BaseMSX/Stages/Spawns").glob("*/generator-windows.json")),relations=len(paired))
    dump(out/"ondas-cobertura.json",summary)
    heads=["rom","fase","id","offset","scroll","tipo","membros_previstos","alocacoes_6502","gatilho_observado","completa_no_percurso","classe","ids_msx","candidatos_msx","assinatura_regional","traco_disparo","traco_alocacao"]
    csvfile(out/"ondas-por-registro.csv",heads,[[e["rom_id"],e["stage"],e["id"],e["rom_offset"],e["scroll_px"],e["type"],e["count"],len(e["controlled_members"]),int(e["trigger_seen"]),int(e["complete_in_route"]),e["classification"]," ".join(e["counterparts"])," ".join(p["id"] for p in e["candidates"]),e["regional_signature"],e["trace"],e["members_trace"]] for e in ledger])
    payload={"arenas":[{k:v[k] for k in ("rom_id","stage","role","classification","plate","MSX_activation","differential_test")} for v in arena],"rows":[[e["id"],e["rom_id"],e["stage"],e["scroll_px"],e["type"],e["count"],e["classification"],e["rom_offset"],2 if e["complete_in_route"] else int(e["trigger_seen"]),e["reason"],e["source"],e["independent_cpu"],e["trace"],e["members_trace"],e["counterparts"],[c["id"] for c in e["candidates"]]] for e in ledger],
             "names":{r["id"]:r["name"] for r in roms if r["platform"]=="NES"},"pages":read(out/"paginas-de-borda.json")["pages"],
             "overview":f'{len(ledger):,} registros de onda em nove edições de NES. Os dois núcleos 6502 reproduziram {summary["native_allocations"]:,} alocações com espaço livre. Os percursos registraram o gatilho de {summary["trigger_seen"]:,} ondas e a formação completa de {summary["complete_in_route"]:,}.'.replace(",","."),
             "method":f'{total} registros de aparecimento ou formação do MSX foram comparados com cada onda do NES. A ordenação de candidatos usa contexto de fase, posição, quantidade e observações em slot. Os pares de formações de Gradius têm alinhamento de sequência e movimento confirmado no código. Nas arenas, as execuções com e sem a alocação de uma única onda isolam seu efeito sobre o chefe ou seus componentes.'}
    html=(ROOT/"tools/wave_review.html").read_text("utf8")
    write(out/"ondas-e-paginas.html",html.replace("/*DATA*/{}",json.dumps(payload,ensure_ascii=False,separators=(",",":")).replace("<",chr(92)+"u003c")))
    print(summary,flush=True)
if __name__=="__main__":main()
