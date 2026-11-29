"""Catálogo por revisão, relações N:N, matriz nos dois sentidos e evidências consultáveis."""
import csv
import io
import sqlite3
from collections import Counter,defaultdict
from pathlib import Path
from common import *

OUT=ROOT/"Comparacao"
CODES=("EXACT","ADAPTED","PARTIAL","SPLIT","MERGED","REPLACED","UNCERTAIN","ABSENT","EXCLUSIVE")
def quoted(x):return json.dumps(x,ensure_ascii=False,separators=(",",":"))
def csvfile(path,heads,rows):
    buf=io.StringIO(newline="");w=csv.writer(buf);w.writerow(heads);w.writerows(rows);write(path,buf.getvalue())
def main():
    nodes={};rels=[];opposite=defaultdict(list);audio_refs=defaultdict(list)
    roms=corpus();byrom={r["id"]:r for r in roms}
    def add(r,ident,title,kind,source,location=None,img=None,audio=None,layer="semantico",status="extraído"):
        if ident in nodes:raise ValueError("Identificador repetido "+ident)
        nodes[ident]={"id":ident,"rom_id":r["id"],"platform":r["platform"],"game":r["game"],"category":kind,"name":str(title),"layer":layer,"source":rel(source) if isinstance(source,Path) else source,"location":str(location or ""),"image":img,"audio":audio,"status":status}
    def group(code,left,right,confidence,evidence,kept,changed,reason,removed=None,added=None):
        assert ((left and right) or (code in ("ABSENT","EXCLUSIVE") and bool(left)!=bool(right))) and all(i in nodes for i in left+right)
        key=sha(quoted([sorted(left),sorted(right)]).encode())[:20]
        obj=dict(id="rel-"+key,classification=code,msx=sorted(left),nes=sorted(right),confidence=confidence,evidence=evidence,preserved=kept,modified=changed,removed=removed,added=added,justification=reason)
        rels.append(obj)
        for a in left+right:opposite[a].append(obj)
    for r in roms:
        b=base(r);rid=r["id"];msx=r["platform"]=="MSX"
        def table(sub,filename):return b/sub/rid/filename
        def fromfile(p,kind,fieldname="name",layer="semantico"):
            if not p.exists():return
            for v in read(p):
                add(r,v["id"],v.get(fieldname,v["id"].split(":")[-1]),kind,p,v.get("offset",v.get("source",v.get("sources",""))),v.get("image"),layer=layer)
        mp=table("Stages/Maps","route-index.json" if msx and r["game"]=="gradius" else "index.json")
        if mp.exists():
            for v in read(mp):
                source_file=mp
                if not msx and r["game"]=="gradius":
                    checked=table("Stages/Maps",f"camera/fase-{v['slot']:02d}.json")
                    extra=read(checked);v=dict(v,image=extra["image"]);source_file=checked
                add(r,v["id"],f"Fase • índice {v['slot']}","fase",source_file,v["source"],v["image"],status="terreno decodificado")
        if r["game"]=="nemesis3":
            for s in (1,4):
                p=table("Stages/Maps",f"cena-{s:02d}/cena.json");v=read(p)
                add(r,v["id"],f"Fase {s}","fase",p,"p00:5345/5404, plano de nomes do VDP",v["panels"],status=v["phase"])
            fromfile(table("Entities/Bosses","cenas.json"),"chefe")
        if msx:
            new=table("Stages/Spawns","wave-index.json")
            for e in read(new)["events"]:
                if e["kind"]=="object_table":continue
                add(r,e["id"],f"Fase {e['stage']} • tipo {e['type']:02X}, posição {e['scroll']}", "onda" if e["kind"]=="group" else "aparecimento de inimigo",
                    new,f"ROM 0x{e['rom_offset']:06X}",status=e["validation"])
            if r["game"]=="salamander":
                for phase in (1,2,6):
                    f=b/"Validation"/rid/f"arena-entry-{phase:02}"/"proof.json";t=read(f)
                    add(r,t["id"],f"Ativação da arena {phase}", "gatilho de chefe",f,f"ROM 0x{t['rom_offset']:06X}",status="comparação do ramo Z80 e ativação durante a partida")
            if r["game"]=="nemesis3":
                f=b/"Validation"/rid/"solar-wave-entry.json";t=read(f)
                add(r,t["id"],"Entrada da ave de fogo no campo solar","gatilho de chefe",f,"mudança do seletor para 06 e composição VDP",status="entrada registrada em openMSX")
            generators=table("Stages/Spawns","generator-windows.json")
            if generators.exists():
                for e in read(generators)["windows"]:
                    add(r,e["id"],f"Gerador {e['selector']} da fase {e['stage']}", "janela de geração",generators,f"ROM 0x{e['rom_offset']:06X}",layer="tecnico",status=e["scope"])
            fromfile(table("Entities/Player","ships.json"),"nave")
            fromfile(table("Entities/Bosses","bosses.json"),"chefe")
            fromfile(table("Entities/Enemies","actor-types.json"),"tipo de entidade")
            fromfile(table("Text/Original","dialogue.json"),"texto original")
            if r["game"]=="salamander":
                fp=table("Text/Original","japones/mensagens.json")
                for v in read(fp):
                    e=nodes[v["id"]];images=v.get("images",[])
                    if v["transcription"] is not None:e["name"]=v["transcription"].replace("\n"," / ") or "Entrada vazia"
                    elif v.get("proofs"):e["name"]=f"Ilustração {v['ordinal']} da sequência narrativa"
                    e.update(source=rel(fp),image=images[0] if images else None,status=v["status"])
            external=table("Mechanics","segundo-cartucho.json")
            if external.is_file():
                guest=read(external);add(r,guest["id"],guest["name"],"mecânica",external,"p03:B599 e p00:5BA5/5BFE",guest["map"])
            fromfile(table("HiddenContent","verified.json"),"segredo")
            fromfile(table("Mechanics","logic.json"),"mecânica")
            for p in sorted((b/"Graphics/UI"/rid).glob("*.png")):
                add(r,f"{rid}:display:{p.stem}",p.stem.replace("_"," "),"tela",p,"Montagem das tabelas da ROM em tools/msx.py e tools/msx_content.py",rel(p))
            for p in sorted((b/"Graphics/Animations"/rid).glob("*/index.json")):
                v=read(p);label={"intro-en":"Apresentação • BIOS internacional","intro-jp":"Apresentação • BIOS japonesa","ending-good":"Encerramento com a condição de Nemesis 2","ending-other":"Encerramento alternativo"}[v["name"]]
                add(r,v["id"],label,"sequência visual",p,v["stimulus"],v["animation"],status="quadros de VDP e replay de escritas em VRAM")
            for p in sorted((b/"Audio/Original"/rid).glob("cmd-*.json")):
                v=read(p);add(r,v["id"],v["name"],"áudio",p,f"Comando {v['cmd']:02X} • "+str(v["reference_context"]),audio=v["wav"])
            for p in sorted((b/"Audio/SFX"/rid).glob("cmd-*.json")):
                v=read(p);add(r,v["id"],v["name"],"efeito sonoro" if v["category"]=="efeito" else "áudio",p,f"Comando {v['cmd']:02X} • CPU {v['dispatch_cpu']:04X}",audio=v["wav"])
            p=table("Entities/Enemies","dispatch.json")
            if p.is_file():
                for v in read(p)["entries"]:add(r,f"{rid}:enemy:{v['type']}",f"Inimigo {v['type']:02X}","inimigo",p,f"p01:{v['cpu']:04X} / init {v['init_cpu']:04X}",layer="tecnico" if table("Entities/Enemies","actor-types.json").is_file() else "semantico")
            for p in sorted((b/"Stages/Spawns"/rid).glob("stage-*.json")):
                v=read(p)
                for ix,spawn in enumerate(v["objects"]):
                    add(r,f"{rid}:spawn:{v['stage']}:{ix}",f"Objeto {spawn[0]} em ({spawn[1]}, {spawn[2]})","spawn",p,v["table"],status="posição e condição na ROM")
            for v in read(table("ReverseEngineering","ranges.json")):
                add(r,v["id"],v["symbol"],"intervalo anotado",v["source"],f"0x{v['offset']:06X}+{v['length']} bytes",layer="tecnico")
        else:
            if r["game"]=="gradius":
                fromfile(table("Text/Original","gradius/letreiros.json"),"letreiro")
                fromfile(table("Text/Original","gradius/palavras.json"),"palavra na interface")
                fromfile(table("HiddenContent","autoteste.json"),"segredo")
            credits=table("Text/Original","creditos/cartoes.json")
            if credits.is_file():fromfile(credits,"texto de encerramento")
            p=table("Entities/Player","player.json")
            if p.exists():
                v=read(p);img=next((s["image"] for s in v["metasprites"] if s["id"].endswith(":01")),None)
                add(r,v["id"],v["name"],"nave",p,f"CPU {v['speed_cpu']:04X} e {v['animation_cpu']:04X}",img)
            fromfile(table("Entities/Enemies","types.json"),"inimigo","type_byte")
            fromfile(table("Entities/Bosses","bosses.json"),"chefe")
            late=table("Entities/Bosses","late-encounters.json")
            if late.exists():
                for v in read(late):
                    add(r,v["id"],v["name"],"encontro" if v["semantic_role"].startswith("entidade móvel") else "chefe",late,v["source"],v["image"],status=v["semantic_role"])
            dt=table("Entities/Enemies","dispatch-types.json")
            if dt.exists():
                for v in read(dt):
                    src=v["by_stage"][0]["data"] if v["by_stage"] else "tabela de spawn"
                    add(r,v["id"],v["name"],"tipo de entidade",dt,src,status="rotinas e estados observados" if v["by_stage"] else "tipo referenciado no spawn")
            fromfile(table("Entities/Weapons","weapons.json"),"arma")
            fromfile(table("Entities/Projectiles","projectiles.json"),"projétil")
            p=table("HiddenContent","controller.json")
            if p.is_file():
                for v in read(p):add(r,v["id"],v["name"],"segredo",p,v["trial"],status=v["status"])
            p=table("Stages/Spawns","waves.json")
            if p.exists():
                for v in read(p)["events"]:
                    pos=v.get("offset",v.get("rom_offset"))
                    add(r,v["id"],f"Fase {v['stage']} • tipo {v['type']:02X} no pixel {v['scroll_px']}","onda",p,f"arquivo 0x{pos:06X}",status=v.get("mode","formação e condição de disparo na ROM"))
            for p in sorted((b/"Stages/Events"/rid).glob("progression-*.json")):
                stage=read(p)
                for x in stage["progression"]["thresholds"]:
                    add(r,x["id"],f"Fase {stage['stage']} • evento na página {x['page']} + {x['pixel']} px","evento de fase",p,f"arquivo 0x{x['offset']:06X}",status="limiar do controlador de progressão da ROM")
            for p in sorted((b/"Stages/Events"/rid).glob("*/route.json")):
                v=read(p);add(r,v["id"],f"Cenário {v['requested_index']}","rota amostrada",p,v["stage_identity"],v["sequence"],layer="observacao")
            for p in sorted((b/"Stages/Maps"/rid).glob("observed-*/index.json")):
                v=read(p);add(r,v["id"],f"Fase {v['slot_base_zero']+1} • percurso observado","rota amostrada",p,v["source"],v["gameplay"],layer="observacao",status="percurso por scroll e captura, ver máscara de reconstrução")
            for p in sorted((b/"Stages/Maps"/rid).glob("observed-*/chr-proof.json")):
                v=read(p);add(r,f"{rid}:cropped-CHR:{v['stage']}",f"Fase {v['stage']} • tiles do CHR confirmados","terreno por CHR",p,v["records"],v["image"],layer="observacao")
            fromfile(table("Graphics/Sprites","composed/index.json"),"metasprite","logical_index","tecnico")
        if msx and r["game"]=="gradius2":
            fromfile(table("Mechanics","viagem.json"),"mecânica")
            fromfile(table("Stages/Events","zonas-musicais.json"),"evento musical")
        if r["game"]=="gradius":fromfile(table("Entities/Enemies","tentaculos/entidade.json"),"entidade articulada")
        fromfile(table("Text/Original","screen-words.json"),"palavra na interface")
        fromfile(table("Entities/PowerUps","upgrades.json"),"melhoria")
        fromfile(table("Graphics/Sprites","index.json"),"sprite de hardware","id","tecnico")
        fromfile(table("Graphics/Tiles","index.json"),"tile CHR","first_index","tecnico")
        p=table("Text/Original","ascii.json")
        for v in read(p):
            if v["status"]=="lexical-candidate":add(r,v["id"],v["text"],"sequência ASCII",p,f"0x{v['offset']:06X}",layer="observacao",status="uso visual inconclusivo")
        if not msx:
            library="lifeforce-pal" if r["region"]=="Europe" else "lifeforce"
            if r["game"]!="salamander":library=r["game"]
            native=table("Audio/Original","comandos/index.json")
            for entry in read(native):
                v=read(ROOT/entry["source"]);labels=[i["label"] for i in v["labels_from_auxiliary_reference"] if i["label"]]
                control=v["command"]==0 or (r["game"]=="salamander" and v["command"]==0x47)
                evidence=table("Audio/Instruments",f"cmd-{v['command']:02x}.json")
                add(r,v["id"],labels[0] if labels else f"Comando sonoro {v['command']:02X}","controle de áudio" if control else "áudio",evidence,f"CPU {v['driver']['init_cpu']:04X}, comando {v['command']:02X}",audio=v["audio"],layer="tecnico" if control else "semantico",status=v["status"])
            traces=read(table("Validation","audio-motifs.json"))
            for p in sorted((b/"Audio/Original/referencias-nsfe"/library/"tracks").glob("*.json")):
                v=read(p);k=v["id"];uses=v["driver_touched_PRG"].get(rid)
                if not uses:continue
                ratio=uses["matched_touched_bytes"]/max(1,uses["touched_bytes"])
                if not uses["touched_bytes"]:continue
                hits=[dict(x,scenario=t["scenario"],source=t["source"]) for t in traces for x in t["hits"] if x["reference"]==k]
                h=max(hits,key=lambda q:(q["equal_intervals"],q["rhythm_agreement"],q["scenario"].startswith("stage-"),q["source"]),default=None)
                audible=bool(h and h["equal_intervals"]>=24 and h["rhythm_agreement"]>=.72 and h["distinct_intervals"]>=4)
                ident=f"{rid}:aux:{library}:{v['track']:02d}"
                add(r,ident,v["label"] or f"Comando auxiliar {v['track']}","áudio",p,f"{uses['matched_touched_bytes']}/{uses['touched_bytes']} bytes tocados coincidem com PRG",audio=v["audio"],layer="auxiliar",status="motivo ouvido no cartucho" if audible else "referência NSFe, atribuição individual pendente")
                audio_refs[k].append((ident,audible,h,ratio))
        native=table("Audio/Rendered","partida-openmsx.json" if msx else "partida-nestopia.json")
        if native.exists():add(r,rid+":run-audio:partida","Partida no openMSX" if msx else "Partida no Nestopia","gravação de partida",native,"3.600 quadros do cartucho",audio=rel(native.with_suffix(".wav")),layer="observacao")
    ships=[x for x in nodes.values() if x["game"]=="gradius" and x["category"]=="nave" and x["image"]]
    left=[x["id"] for x in ships if x["platform"]=="MSX"];right=[x["id"] for x in ships if x["platform"]=="NES"]
    if left and right:group("ADAPTED",left,right,.98,[{"sources":[x["source"] for x in ships],"methods":["lógica de movimento e leitura do controle","posição, seleção e composição dos sprites confirmadas na RAM e no hardware de vídeo"]}],"Identidade da nave jogável, controle e inclinação.","Padrões, composição, limites de movimento e registradores.","A identificação une o papel de jogador e os componentes que cada cartucho coloca nas coordenadas da nave.")
    for key in ("speed","missile","double","laser","option","shield"):
        matched=[n for n in nodes.values() if n["id"].endswith(":upgrade:"+key)]
        original=next(n for n in matched if n["platform"]=="MSX");record=next(s for s in read(ROOT/original["source"]) if s["id"]==original["id"])
        targets=[n["id"] for n in matched if n["platform"]=="NES"]
        group("ADAPTED",[original["id"]],targets,.95,[{"sources":[n["source"] for n in matched],"routines":[{"id":n["id"],"addresses":next(s["code_references"] for s in read(ROOT/n["source"]) if s["id"]==n["id"])} for n in matched]}],record["function"],record["adaptation"],"O mesmo papel no equipamento está presente em rotinas de ativação, movimento, tiro ou contato nos dois processadores.")
    for name in sorted({v["name"] for v in nodes.values() if v["category"]=="palavra na interface"}):
        scope=[v for v in nodes.values() if v["category"]=="palavra na interface" and v["name"]==name]
        L=[v["id"] for v in scope if v["platform"]=="MSX"];R=[v["id"] for v in scope if v["platform"]=="NES"]
        if L and R and name in ("PLAYER","PLAYERS","KONAMI","SELECT","START"):
            group("EXACT",L,R,.93,[{"sources":[q["source"] for q in scope],"methods":["sequência de glifos na tabela de nomes","léxico de menu e imagem da mesma captura"]}],"Palavra e função no menu ou crédito.","Representação dos glifos por plataforma.","Equivalência limitada à palavra exibida. A relação não se estende à tela inteira.")
    # Identidades editoriais têm contextos de origem e destino, transcrições nativas e prova de reprodução.
    musical=read(OUT/"musica-dos-cartuchos.json")["candidates"]
    families={("salamander","1b"):{("salamander","25")},("salamander","1e"):{("salamander","28")},
              ("salamander","1f"):{("salamander","2e")},("salamander","20"):{("salamander","37")},
              ("salamander","21"):{("salamander","3a")},("salamander","32"):{("salamander","3d")},
              ("gradius","47"):{("gradius","f7")},("nemesis3","0a"):{("salamander","22"),("gradius2","74"),("gradius","a5")},
              ("nemesis3","0b"):{("salamander","3a")}}
    by_source=defaultdict(list)
    for m in musical:
        a=m["msx"];b=m["nes"];left_cmd=a.split(":")[-1];cmd=left_cmd.removeprefix("cmd-")
        if not left_cmd.startswith("cmd-") or (nodes[b]["game"],b.split(":")[-1]) not in families.get((nodes[a]["game"],cmd),set()):continue
        hit=m["native_alignment"];actual=m["nes_validation"]["best_gameplay_motif"] or {}
        used=m["nes_validation"]["cartridge_request_instances"]
        if hit["equal_intervals"]<30 or hit["distinct_intervals"]<4 or hit["rhythm_agreement"]<.87:continue
        if not (used or (actual.get("equal_intervals",0)>=24 and actual.get("rhythm_agreement",0)>=.72)):continue
        by_source[a].append({"nes_id":b,"msx_track":m["msx_data"],"nes_track":m["nes_data"],"reference_match":hit,
                 "in_game_match":{"source":actual.get("hardware_trace") or m["nes_data"],"request_instances":used,"motif":actual},
                 "native_driver":True})
    for src,details in sorted(by_source.items()):
        group("ADAPTED",[src],[k["nes_id"] for k in details],.97,details,"Sequência de intervalos, articulação rítmica e função do tema ou jingle.",
              "Canais, timbres e extensão do arranjo. Algumas faixas ocupam outra posição na progressão.",
              "Os dois drivers originais reproduzem o motivo. Uma chamada observada na ROM de destino ou uma gravação da partida corrobora seu uso pelo jogo.")
    msx_sal=next(r for r in roms if r["platform"]=="MSX" and r["game"]=="salamander")
    nes_sal=[r for r in roms if r["platform"]=="NES" and r["game"]=="salamander"]
    slot=read(base(msx_sal)/"Mechanics"/msx_sal["id"]/"segundo-cartucho.json")
    group("EXCLUSIVE",[slot["id"]],[],.99,[{"data":nodes[slot["id"]]["source"],"guest":slot["guest"],"signatures":slot["source_slots"],"tested_NES":[i["id"] for i in slot["NES_cartridges"]]}],
          "O motor de Salamander lê os bancos físicos do cartucho vizinho identificado como Nemesis 2.",None,
          "Os vinte blocos totalizam 1.137 bytes e coincidem na RAM do MSX com um segundo cartucho inserido. As nove placas originais do corpus NES oferecem ao jogo um cartucho. Esta classificação se limita à dependência física do segundo cartucho.")
    pair_evidence={}
    for boss,msx_stage,nes_stage in ((1,1,1),(2,2,2),(7,6,6)):
        left=msx_sal["id"]+f":boss:{boss:02x}";right=[r["id"]+f":boss:arena-{nes_stage:02d}" for r in nes_sal]
        if boss==1:
            g2=next(r for r in roms if r["platform"]=="NES" and r["game"]=="gradius2")
            right.append(g2["id"]+":boss:gauntlet-brain")
        msx_record=next(v for v in read(ROOT/nodes[left]["source"]) if v["id"]==left)
        own=base(msx_sal)/"Validation"/msx_sal["id"]/f"world-{msx_stage:02d}"/"route.json"
        natural=[x for x in read(own)["snapshots"] if x["boss"]==boss and x["stage"]==msx_stage]
        assert natural
        evidence=[{"msx_dispatch":msx_record["initialization"],"msx_animation":msx_record["animation"],"msx_natural_encounter":natural[0]["VRAM"],"msx_room":rel(own)}]
        for n in right:
            record=next(x for x in read(ROOT/nodes[n]["source"]) if x["id"]==n)
            best=max(record["observations"],key=lambda a:a["pixels_proven"])
            evidence.append({"nes":n,"hardware":record["source"],"frame":best["frame"],"wire_offset":best["wire_offset"],"pixels_confirmed":best["pixels_proven"],"image":record["image"],"poses":record["animation"],"proof":record["ppu_oam_proof"],"room_events":record["progression"]})
        kept={1:"Corpo cerebral, olho e apêndices de segmentos azuis móveis.",2:"Núcleo em uma carcaça mecânica e braços segmentados que giram ao redor dele.",7:"Esfera translúcida com nervuras, núcleo e olho na parte inferior, presente no confronto tardio da operação."}[boss]
        differences="Desenho, escala e movimento dos componentes. Gradius II reencontra o chefe na sequência de combates da fase 5." if boss==1 else "Desenho, escala, cores e comportamento ao redor do núcleo."
        group("ADAPTED",[left],right,.97 if boss==1 else .94,evidence,kept,differences,"A morfologia e o movimento concordam com a função de chefe no roteiro. A ativação do tipo foi observada em openMSX e a arena do NES foi verificada pelos dados de vídeo das ROMs.")
        pair_evidence[boss]=evidence
    beh=read(OUT/"curvas-de-entrada.json")
    group("ADAPTED",[beh["MSX"]["entity"]],[p["entity"] for p in beh["NES"]],.95,[{"native_movement":"Comparacao/curvas-de-entrada.json","cohorts":"Comparacao/ondas-relacoes.json"}],
          "Entrada pela direita em formação contínua e curva para o centro determinada pela altura da nave inimiga.",
          "Percurso após a primeira curva, velocidades e duração da formação.",
          "Os ramos de movimento nativos mudam de sentido nas duas alturas testadas. Os inimigos ocupam o mesmo papel nas formações de abertura de fases homólogas.")
    cohorts=defaultdict(list)
    for v in read(OUT/"ondas-relacoes.json"):cohorts[tuple(v["msx"])].append(v)
    for left,vs in cohorts.items():
        v=vs[0];group(v["classification"],list(left),[i for a in vs for i in a["nes"]],v["confidence"],[a["evidence"] for a in vs],v["preserved"],v["changed"],v["reason"])
    for stageset in read(OUT/"fases-identificadas.json"):
        evidence=list(stageset["evidence"])
        if stageset["msx"].startswith(msx_sal["id"]):
            stage=int(stageset["msx"][-2:]);boss=7 if stage==6 else stage
            evidence.append({"boss_observations":pair_evidence[boss]})
            music_id={1:"1b",2:"1e",6:"20"}[stage]
            link=next(l for l in rels if any(q.startswith(msx_sal["id"]) and q.endswith("cmd-"+music_id) for q in l["msx"]))
            evidence.append({"music_relation":link["id"],"MSX_music_context_stage":3 if stage==2 else stage,"NES_music_context_stage":stage})
        elif "MSX_entity" in evidence[0]:
            group("ADAPTED",[evidence[0]["MSX_entity"]],[item["NES_entity"] for item in evidence],.97,evidence,
                  "Cadeias articuladas que atravessam o campo estelar.","Composição do corpo, cores e suporte de desenho.",
                  "A forma flexionada, as trajetórias em sequência e a função no mesmo trecho de progressão sustentam a identidade dos obstáculos.")
        elif stageset["msx"].startswith("msx-nemesis3"):
            pair=evidence[0];one=pair["MSX_boss"];two=pair["NES_boss"]
            group("ADAPTED",[one["id"]],[two["id"]],.98,[dict(MSX=one["observations"],NES=two,stage_pair=pair["plate"])],
                  "Ave de fogo com bico, asas abertas, corpo em chamas e o papel de chefe do campo solar.",
                  "Desenho, paleta, tamanho e padrões de voo.","As poses reconstruídas dos dois processadores de vídeo mostram a mesma morfologia e o encontro encerra a travessia dos sóis.")
        group(stageset["classification"],[stageset["msx"]],stageset["nes"],stageset["confidence"],evidence,stageset["preserved"],stageset["modified"],
              stageset["name"]+". Os recortes localizados e o percurso nativo fundamentam o pareamento. A classificação abrange a fase e conserva as diferenças de seus elementos individuais.")
    outDb=OUT/"correspondencias.sqlite";temp=OUT/"correspondencias.next.sqlite";temp.unlink(missing_ok=True)
    db=sqlite3.connect(temp);db.executescript("""
    PRAGMA foreign_keys=ON;
    CREATE TABLE rom(id TEXT PRIMARY KEY,platform TEXT,game TEXT,name TEXT,sha256 TEXT UNIQUE,bytes INTEGER,path TEXT);
    CREATE TABLE element(id TEXT PRIMARY KEY,rom_id TEXT REFERENCES rom,platform TEXT,game TEXT,category TEXT,name TEXT,layer TEXT,source TEXT,location TEXT,image TEXT,audio TEXT,status TEXT);
    CREATE TABLE relation(id TEXT PRIMARY KEY,classification TEXT,confidence REAL,preserved TEXT,modified TEXT,removed TEXT,added TEXT,justification TEXT);
    CREATE TABLE member(relation_id TEXT REFERENCES relation,element_id TEXT REFERENCES element,side TEXT,PRIMARY KEY(relation_id,element_id));
    CREATE TABLE evidence(relation_id TEXT REFERENCES relation,ordinal INTEGER,detail_json TEXT,PRIMARY KEY(relation_id,ordinal));
    CREATE TABLE assessment(element_id TEXT PRIMARY KEY REFERENCES element,direction TEXT,classification TEXT,confidence REAL,relations_json TEXT,reason TEXT);
    CREATE TABLE candidate(source_id TEXT REFERENCES element,target_id TEXT REFERENCES element,method TEXT,score REAL,evidence_json TEXT,PRIMARY KEY(source_id,target_id,method));
    CREATE INDEX candidate_target ON candidate(target_id);
    CREATE INDEX category_rom ON element(category,rom_id);
    CREATE VIEW matrix AS SELECT a.direction,e.rom_id,e.id,e.category,e.name,a.classification,a.confidence,a.relations_json,e.source,e.image,e.audio FROM assessment a JOIN element e ON e.id=a.element_id;
    """)
    db.executemany("INSERT INTO rom VALUES(?,?,?,?,?,?,?)",[(r["id"],r["platform"],r["game"],r["name"],r["sha256"],r["size"],r["rom"]) for r in roms])
    db.executemany("INSERT INTO element VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",[tuple(n.values()) for n in nodes.values()])
    for g in rels:
        db.execute("INSERT INTO relation VALUES(?,?,?,?,?,?,?,?)",tuple(g[x] for x in ("id","classification","confidence","preserved","modified","removed","added","justification")))
        for side in ("msx","nes"):
            db.executemany("INSERT INTO member VALUES(?,?,?)",[(g["id"],x,side.upper()) for x in g[side]])
        db.executemany("INSERT INTO evidence VALUES(?,?,?)",[(g["id"],i,quoted(e)) for i,e in enumerate(g["evidence"])])
    rows=[];reports=[];inventory=[]
    for n in nodes.values():
        g=sorted(opposite[n["id"]],key=lambda v:-v["confidence"])
        direction="MSX → NES" if n["platform"]=="MSX" else "NES → MSX"
        c=g[0]["classification"] if g else "UNCERTAIN";conf=g[0]["confidence"] if g else None
        ids=[x["id"] for x in g];other=sorted({el for x in g for el in x["nes" if n["platform"]=="MSX" else "msx"]})
        reason=g[0]["justification"] if g else "Identidade sem contraparte suficientemente demonstrada."
        db.execute("INSERT INTO assessment VALUES(?,?,?,?,?,?)",(n["id"],direction,c,conf,quoted(ids),reason))
        rows.append([direction,n["id"],n["rom_id"],n["category"],n["name"],n["layer"],c,conf,quoted(other),quoted(ids),n["source"]])
    def candidate(i,j,method,score,proof):
        assert nodes[i]["platform"]!=nodes[j]["platform"]
        db.execute("INSERT OR IGNORE INTO candidate VALUES(?,?,?,?,?)",(i,j,method,score,quoted(proof)))
    for item in musical:
        candidate(item["msx"],item["nes"],"intervalos dos drivers originais",item["native_alignment"]["equal_intervals"],item)

    for z in read(OUT/"estrutura-das-fases.json"):
        candidate(z["msx"],z["nes"],"perfil de terreno",z["local_profile_alignment"],z)
    for z in read(OUT/"silhuetas.json"):
        for v in z["candidates"]:candidate(z["source"],v["target"],"silhueta",v["silhouette_iou"],v)
    for z in read(OUT/"silhuetas-de-entidades.json"):
        for v in z["candidates"]:candidate(z["source"],v["target"],"silhueta de entidade composta",v["silhouette_iou"],dict(v,source_image=z["source_image"]))
    for wave in read(OUT/"ondas-msx-para-nes.json"):
        for v in wave["candidates"]:
            for target_id in v["ids"]:
                candidate(wave["id"],target_id,"formação, posição e contexto de fase",v["rank_score"],dict(v,source=wave["source"],route=wave["trace"]))
    for wave in read(OUT/"ondas-por-registro.json"):
        for v in wave["candidates"]:
            candidate(wave["id"],v["id"],"formação, posição e contexto de fase",v["rank_score"],dict(v,source=wave["source"],route=wave["trace"]))
    for z in read(OUT/"ondas-candidatas.json"):
        for v in z["candidates"]:candidate(z["id"],v["id"],"posição de spawn",1-min(1,v["relative_scroll_difference"]),v)
    for z in read(OUT/"textos-candidatos.json"):
        for v in z["candidates"]:candidate(z["id"],v["id"],"alinhamento textual",v["sequence_similarity"],v)
    for z in read(OUT/"motivos-musicais.json"):
        for v in z["hits"]:
            if v["equal_intervals"]<9:continue
            for eid,audible,hit,ratio in audio_refs[v["reference"]]:
                candidate(z["source"],eid,"motivo melódico",v["equal_intervals"],dict(v,in_game=audible,physical_byte_ratio=round(ratio,4)))
    for r in roms:
        ns=[v for v in nodes.values() if v["rom_id"]==r["id"]];cnt=Counter((n["category"],n["layer"]) for n in ns)
        inventory.extend([[r["id"],r["name"],r["platform"],c,l,q] for (c,l),q in sorted(cnt.items())])
        dump(base(r)/"Manifest"/(r["id"]+"-elements.json"),ns)
    headers=["sentido","elemento","rom","categoria","nome","camada","classificação","confiança","contrapartes","relações","origem"]
    csvfile(OUT/"matriz.csv",headers,rows)
    for pl in ("MSX","NES"):csvfile(OUT/("matriz-"+pl+".csv"),headers,[x for x in rows if x[0].startswith(pl)])
    csvfile(OUT/"inventario.csv",["rom","nome","plataforma","categoria","camada","quantidade"],inventory)
    for platform in ("MSX","NES"):
        chosen=[r for r in roms if r["platform"]==platform];directory=ROOT/("Base"+platform)
        doc="# Base"+platform+"\n\nO manifesto contém "+str(len(chosen))+" revisões originais. As referências de arquivo nos JSON são relativas à raiz do projeto. As cópias de ROM, bancos, imagens, áudios e observações desta plataforma ficam nesta árvore.\n\n"
        for r in chosen:
            doc+="- "+r["name"]+" — [metadados e elementos](../Manifest/"+r["id"]+"-elements.json) · [ROM](../ROMs/"+Path(r["rom"]).name+")\n"
        doc+="\n[ROMs e hashes](../Manifest/roms.json) · [Manifesto de todos os arquivos](../Manifest/arquivos.json) · [Auditoria entre plataformas](../../Comparacao/auditoria.md)\n"
        write(directory/"Documentation/guia.md",doc)
    dump(OUT/"relacoes.json",rels)
    for cat,file in [("ABSENT","ausencias"),("EXCLUSIVE","exclusividades")]:
        sel=[x for x in rows if x[6]==cat]
        dump(OUT/(file+".json"),{"classification":cat,"scope":"Casos sustentados por cobertura suficiente dos dois lados.","count":len(sel),"records":sel,"unresolved":sum(x[6]=="UNCERTAIN" for x in rows),"uncertainty_matrix":"matriz.csv"})
    db.commit();assert db.execute("PRAGMA integrity_check").fetchone()==("ok",) and not db.execute("PRAGMA foreign_key_check").fetchall();db.close();os.replace(temp,outDb)
    print("elementos",len(nodes),"relações",len(rels),"compartimentos",dict(Counter(q["layer"] for q in nodes.values())),flush=True)
if __name__=="__main__":main()
