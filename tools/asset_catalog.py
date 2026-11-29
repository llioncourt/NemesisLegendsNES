"""Inventário dos arquivos e pares de assets com evidência extraída dos dois cartuchos."""
import csv
import io
import json
import math
from collections import Counter,defaultdict
from fractions import Fraction
from asset_rom import *

HERE=ROOT/"Comparacao"
def csvfile(path,cols,data):
    stream=io.StringIO(newline="")
    w=csv.writer(stream);w.writerow(cols);w.writerows(data)
    write(path,b"\xef\xbb\xbf"+stream.getvalue().encode("utf-8"))

def musical(rows,items,match):
    clips=defaultdict(list)
    for a in items:
        if a["category"]!="partituras":continue
        for ci,c in enumerate(read(ROOT/a["file"])["channels"]):
            if c["stop"] not in ("fim","loop") or c.get("format")=="raw" or c.get("dialect")=="period":continue
            notes=c["notes"]
            if len(notes)<16:continue
            sig=tuple((x[2],x[1]-x[0],notes[i+1][0]-x[0] if i+1<len(notes) else 0) for i,x in enumerate(notes))
            clips[rows[a["rom"]]["platform"],sig].append((a,ci))
    def fingerprint(seg):
        ds=[z[1] for z in seg]+[z[2] for z in seg[:-1]]
        div=math.gcd(*ds) or 1
        return tuple(z[0]-seg[0][0] for z in seg)+tuple(d//div for d in ds)
    bank=defaultdict(list);best={};seqs={}
    for (platform,sig),entries in clips.items():
        seqs[id(sig)]=sig
        if platform!="NES":continue
        for j in range(len(sig)-15):
            seg=sig[j:j+16]
            if len({s[0] for s in seg})>=5:bank[fingerprint(seg)].append((id(sig),j))
    for (platform,sig),entries in clips.items():
        if platform!="MSX":continue
        for i in range(len(sig)-15):
            seg=sig[i:i+16]
            if len({s[0] for s in seg})<5:continue
            for sid,j in bank.get(fingerprint(seg),[]):
                other=seqs[sid];key=id(sig),sid
                if key in best:
                    l,pi,pj,_,_=best[key]
                    if l>=len(sig)-i or (i<pi+l and j-i==pj-pi):continue
                l=16;delta=other[j][0]-sig[i][0];q=Fraction(other[j][1],sig[i][1])
                while i+l<len(sig) and j+l<len(other):
                    x,y=sig[i+l],other[j+l]
                    if y[0]-x[0]!=delta or x[1]*q!=y[1] or sig[i+l-1][2]*q!=other[j+l-1][2]:break
                    l+=1
                if key not in best or l>best[key][0]:best[key]=(l,i,j,delta,q)
    for (sa,sb),(l,i,j,delta,q) in best.items():
        ga=defaultdict(list);gb=defaultdict(list)
        for a,ci in clips["MSX",seqs[sa]]:ga[a["rom"]].append((a,ci))
        for b,ci in clips["NES",seqs[sb]]:gb[b["rom"]].append((b,ci))
        for aa in ga.values():
            for bb in gb.values():
                a,ca=aa[0];b,cb=bb[0]
                match(a,b,f"Frase musical · {l} notas","PARTIAL","alta para a frase",
                      f"{l} notas consecutivas com os mesmos intervalos, durações e pausas proporcionais.",
                      {"MSX_channel_index":ca,"NES_channel_index":cb,"MSX_first_note":i,"NES_first_note":j,"length":l,
                       "shift_semitones":delta,"NES_to_MSX_duration":str(q),"msx_aliases":[z["id"] for z,c in aa[1:]],"nes_aliases":[z["id"] for z,c in bb[1:]]})

def build():
    rows={r["id"]:r for r in corpus()};items=[];index={}
    for r in rows.values():
        folder=base(r)/"AssetsROM"/r["id"]
        group=[a for f in sorted(folder.glob("index-*.json")) for a in read(f)["assets"]]
        for a in group:
            if a["id"] in index or not (ROOT/a["file"]).is_file():raise ValueError(a["id"])
            index[a["id"]]=a
        items.extend(group)
        dump(folder/"lista.json",{"rom":r["rom"],"sha256":r["sha256"],"counts_by_category":dict(Counter(x["category"] for x in group)),"assets":group})
    from asset_shapes import build as compare_shapes
    outline_pairs,shape_report=compare_shapes()
    matches=[]
    def match(a,b,label,classification,confidence,basis,detail=None):
        detail=dict(detail or {})
        shape=outline_pairs.get((a["id"],b["id"]))
        if shape:
            detail["native_silhouette"]=shape
            basis+=f' A silhueta coincide nos {shape["foreground_pixels"]} pixels visíveis, em {shape["width"]} × {shape["height"]}.'
        matches.append(dict(msx=a["id"],nes=b["id"],label=label,classification=classification,confidence=confidence,evidence=basis,detail=detail or {}))
    for r in (r for r in rows.values() if r["platform"]=="MSX"):
        m=lambda name:index[r["id"]+"/"+name]
        for n in (n for n in rows.values() if n["platform"]=="NES" and n["game"]==r["game"]):
            w=lambda name:index[n["id"]+"/"+name]
            if r["game"]=="gradius":
                menu=m("textos/menu-do-titulo")
                menu_lines=(ROOT/menu["file"]).read_text(encoding="utf8").splitlines()
                for i,slot in ((2,1),(3,2),(0,4)):
                    end=f"textos/pacote-{slot:02x}"
                    if n["id"]+"/"+end not in index:continue
                    nes=w(end)
                    right=(ROOT/nes["file"]).read_text(encoding="utf8").strip()
                    assert "".join(menu_lines[i].split())=="".join(right.split())
                    match(menu,nes,"Gradius · "+right,"PARTIAL","alta",
                          "Uma linha do pacote de menu do MSX e o letreiro individual do NES contêm os mesmos caracteres quando se retiram os espaços.",
                          {"scope":"linha dentro do menu","MSX_line":menu_lines[i],"NES_line":right})
                left=m("textos/game-over");right=w("textos/pacote-28")
                msx_lines=(ROOT/left["file"]).read_text(encoding="utf8").splitlines()
                nes_line=(ROOT/right["file"]).read_text(encoding="utf8").strip()
                assert " ".join(msx_lines[0].split())=="GAME OVER" and " ".join(nes_line.split()).endswith("GAME OVER")
                match(left,right,"Gradius · fim de partida","PARTIAL","alta",
                      "As duas rotinas imprimem GAME OVER. O pacote do MSX acrescenta CONTINUE F5 e o pacote do NES identifica o primeiro jogador.",
                      {"MSX_lines":msx_lines,"NES_line":nes_line})
                if n["region"] in ("USA","Europe"):
                    left=m("textos/volta-5-internacional");right=w("textos/final-00")
                    msx=(ROOT/left["file"]).read_text(encoding="utf8").strip()
                    nes=(ROOT/right["file"]).read_text(encoding="utf8").strip()
                    assert msx+"!"==nes
                    match(left,right,"Gradius · felicitação de fim de volta","ADAPTED","alta",
                          "As duas rotinas de encerramento imprimem CONGRATULATIONS. O NES termina a palavra com exclamação. "
                          "O MSX seleciona este texto na quinta volta em máquinas com o conjunto internacional de caracteres.",
                          {"scope":"mensagem de encerramento","MSX_text":msx,"NES_text":nes})
                for i,k in enumerate((1,3,2)):
                    match(m(f"naves/normal-{i}"),w(f"naves/ficha-{k:02x}-chr-0"),["Nave · voo reto","Nave · subida","Nave · descida"][i],
                          "ADAPTED","alta","A tabela MSX 0x99EB e o seletor de inclinação do jogador NES escolhem a mesma manobra. As peças foram compostas nas posições e cores de cada jogo.")
                for i in range(4):
                    for j in (4,5):
                        match(m(f"satelites/option-{i:02d}"),w(f"satelites/ficha-{j:02x}-chr-0"),"Option · ciclo de animação","ADAPTED","alta",
                              "A tabela de animação da Option no MSX e os slots de Option no NES controlam o mesmo satélite. A relação cobre o ciclo.")
                for state,k in (("queda",10),("solo",8)):
                    match(m("tiros/missil-"+state+"-0"),w(f"tiros/ficha-{k:02x}-chr-0"),"Míssil · "+state,"ADAPTED","alta",
                          "O código de movimento de cada jogo escolhe a ficha do projétil ao cair ou tocar o solo.")
                for phase in range(1,5):
                    match(m(f"tiros/normal-{phase}"),w("tiros/ficha-06-chr-0"),"Tiro frontal · alinhamento "+str((phase-1)*2)+" px","ADAPTED","alta",
                          "No MSX, a rotina de tiro seleciona um dos quatro tiles de alinhamento. No NES, o primeiro modo da tabela de disparos aponta para a ficha 0x06.")
                    match(m(f"tiros/laser-{phase}"),w("tiros/ficha-07-chr-0"),"Laser · alinhamento "+str((phase-1)*2)+" px","ADAPTED","alta",
                          "O MSX repete o tile na faixa do laser. O modo de laser no NES seleciona a ficha 0x07 e desloca o projétil 12 pixels por atualização. A equivalência é da arma.",{"scope":"função de arma e desenho do projétil"})
                match(m("tiros/double"),w("tiros/ficha-24-chr-0"),"Double · disparo diagonal","ADAPTED","alta",
                      "A direção é diagonal ascendente nos dois cartuchos. No MSX a rotina grava o padrão e a cor nos atributos do sprite. No NES o segundo disparo do modo Double seleciona a ficha 0x24.")
            if r["game"] == "salamander":
                for axis, offset, directions in (("horizontal",0,("subida","descida")),("vertical",7,("esquerda","direita"))):
                    for player in (1,2):
                        prefix = "postura" if player == 1 else "postura-j2"
                        for nes_pose, msx_pose in (("reto-a",offset),("reto-b",offset),(directions[0],offset+1),(directions[1],offset+2)):
                            left = m(f"naves/{prefix}-{msx_pose:02d}")
                            right = w(f"naves/j{player}-{axis}-{nes_pose}")
                            match(left,right,f"Nave J{player} · {axis} · {nes_pose}","ADAPTED","alta",
                                  "O seletor de direção de cada ROM escolhe a postura e o cartucho escolhe as cores pelo jogador. "
                                  "Em voo reto o NES alterna dois desenhos do propulsor.",
                                  {"scope":"postura do mesmo jogador no mesmo eixo","NES_selector_file":right["source"]["flight_selector_file"],
                                   "MSX_input_selector":0x82a1,"MSX_movement_table":0xa2f5})
                        hz = 50 if n["region"] == "Europe" else 60
                        right = w(f"animacoes/j{player}-{axis}-explosao")
                        match(m(f"animacoes/explosao-da-nave-{hz}hz"),right,f"Explosão da nave J{player} · {axis}","ADAPTED","alta",
                              "A rotina de morte do jogador inicia a explosão em ambas as versões. O MSX desenha quatro quadros com quatro atualizações cada. "
                              "O NES desenha três, por oito, onze e onze atualizações.",{"scope":"animação de destruição do jogador"})
            if r["game"] == "gradius2":
                left=m("ataques/mira-da-torreta");right=w("ataques/mira-da-torreta")
                ml=read(ROOT/left["file"]);nr=read(ROOT/right["file"])
                match(left,right,"Gradius 2 / Gradius II · canhão que acompanha a nave e dispara","ADAPTED","alta para a mecânica de mira e ataque",
                      "Em ambas as ROMs, o inimigo calcula a direção da nave, escolhe o desenho do cano e pede um projétil quando a nave está no setor de tiro. "
                      "No MSX o código recalcula a mira a cada quatro atualizações e seleciona até seis poses. No Famicom oito índices de ângulo apontam para cinco desenhos.",
                      {"scope":"seleção visual de mira e disparo do canhão de cenário","MSX_shape_assets":len(ml["frame_assets"]),
                       "NES_shape_assets":len(nr["frame_assets"]),"NES_record_by_heading":nr["headings"]})
                for player in (1,2):
                    for nes_pose, msx_pose in (("reto-a",0),("reto-b",0),("subida",1),("descida",2)):
                        right = w(f"naves/j{player}-horizontal-{nes_pose}")
                        match(m(f"naves/estado-0-{msx_pose}"),right,f"Nave · Gradius 2 MSX e Gradius II NES · J{player} · {nes_pose}",
                              "ADAPTED","alta para a postura","A tabela do MSX começa em A889 e seleciona voo reto, subida e descida. "
                              "A rotina do NES escolhe a ficha pela mesma manobra e possui uma base visual para cada jogador.",
                              {"scope":"postura da nave entre os dois jogos","NES_selector_file":right["source"]["flight_selector_file"]})
    for mr in (r for r in rows.values() if r["platform"]=="MSX" and r["game"] in ("gradius2","salamander","nemesis3")):
        games = ("gradius2",) if mr["game"]=="nemesis3" else (mr["game"],)
        for nr in (r for r in rows.values() if r["platform"]=="NES" and r["game"] in games):
            get_m=lambda key:index[mr["id"]+"/"+key]
            get_n=lambda key:index[nr["id"]+"/"+key]
            axes=("horizontal","vertical") if nr["game"]=="salamander" else ("horizontal",)
            for axis in axes:
                for player in (1,2):
                    start=f"j{player}-{axis}-"
                    for phase in (0,2,4,6):
                        a=get_m(f"tiros/tiro-{axis}-{phase}")
                        z=get_n("tiros/"+start+"tiro-frontal")
                        match(a,z,f"Tiro frontal · {axis} · J{player} · alinhamento {phase} px","ADAPTED","alta para a função",
                              "O disparo básico criado pela rotina de tiro segue o eixo da fase. O MSX escolhe o padrão pela posição dentro do tile. "
                              "O NES escolhe um metasprite e aplica os atributos do jogador.",{"MSX_native_tile":a["source"]["tile"],
                              "NES_native_record":z["details"]["record"],"scope":"disparo principal e representação gráfica"})
                    if mr["game"]=="salamander":
                        a=get_m("animacoes/laser-"+axis)
                        z=get_n("tiros/"+start+"laser-5-0")
                        match(a,z,f"Laser · {axis} · J{player}","ADAPTED","alta para a arma",
                              "O laser do MSX cresce repetindo o tile de feixe a partir da nave. No NES a rotina de laser escolhe duas fichas por extensão. "
                              "A relação identifica a arma e referencia um de seus estados gráficos finais.",{"scope":"arma e extensão do feixe"})
                    elif mr["game"]=="gradius2":
                        match(get_m("tiros/double-subida"),get_n("tiros/"+start+"double"),f"Double · disparo diagonal · J{player}",
                              "ADAPTED","alta para a arma","O projétil diagonal do MSX anda seis pixels para cima e seis para a direita. "
                              "A segunda ficha do modo Double do NES lança o disparo para cima e para a direita.",{"scope":"disparo diagonal"})
                        for level in (1,2):
                            match(get_m(f"animacoes/laser-nivel-{level}"),get_n("tiros/"+start+"laser-5-0"),
                                  f"Laser nível {level} · J{player}","ADAPTED","alta para a arma",
                                  "O MSX aumenta o comprimento do laser repetindo o tile. O NES seleciona a ficha de acordo com a extensão do laser.",
                                  {"scope":"arma e extensão do feixe"})
    from asset_arm_matches import build as compare_arms
    compare_arms(rows,items,index,match)
    from asset_msx_gradius2_mount_matches import build as compare_turrets
    compare_turrets(rows,items,index,match)
    from asset_stage_matches import build as match_stages
    match_stages(rows,items,index,match)
    from asset_enemy_matches import build as match_bosses
    match_bosses(rows,items,index,match)
    from asset_moai_matches import build as match_statues
    match_statues(rows,index,match)
    from asset_squad_matches import build as match_squads
    match_squads(rows,items,index,match)
    sal=next(r for r in rows.values() if r["platform"]=="MSX" and r["game"]=="salamander")
    for n in (r for r in rows.values() if r["platform"]=="NES" and r["game"]=="salamander"):
        title_m=index[sal["id"]+"/telas/titulo-menu"];title_n=index[n["id"]+"/telas/titulo"]
        match(title_m,title_n,"Salamander / Life Force · tela de título e seleção de jogadores","ADAPTED","alta",
              "As rotinas de inicialização desenham o nome do jogo acima da seleção de jogadores. O MSX usa nove faixas de tiles e peças de sprite. "
              "O NES usa os dados de CHR, nametable, atributos e paleta da sua revisão.",
              {"scope":"tela de título e função do menu","MSX_modes":["1PLAYER","EXCHANGE","DUALPLAY"],"NES_modes":["1 PLAYER","2 PLAYERS"]})
        text_m=index[sal["id"]+"/textos/menu-jogadores"];text_n=index[n["id"]+"/textos/menu-de-titulo"]
        match(text_m,text_n,"Salamander / Life Force · texto das opções do menu","PARTIAL","alta",
              "A opção para um jogador aparece nos dois cartuchos. No MSX há rótulos separados para EXCHANGE e DUALPLAY. "
              "O menu de título desta edição de NES oferece um único rótulo para dois jogadores.",
              {"scope":"texto da seleção de jogadores","MSX_glyph_lines":text_m["details"]["lines"],"NES_glyph_lines":text_n["source"]["native_lines"]})
        key=sal["id"]+"/cenas/final-cartela-00-en"
        if key in index:
            match(index[key],index[n["id"]+"/cenas/final-cenario"],"Planeta visto do espaço durante o encerramento de Salamander","PARTIAL","alta para o motivo visual",
                  "O ramo do MSX desenha ZELOS FORCE, um planeta vermelho, anel e duas esferas. O roteiro final do NES carrega um planeta verde sobre estrelas. A composição no centro da tela e a posição depois da última fase sustentam o paralelo. A identidade do planeta do NES segue em aberto.",
                  {"scope":"motivo visual do planeta e contexto de encerramento","NES_ending_scene":"fundo antes dos sprites","MSX_branch":"primeiro"})
    spark=next(a for a in items if a["role"]=="effect.impact.animation")
    def outline(a):
        im=Image.open(ROOT/a["file"]).convert("RGBA").getchannel("A").point(lambda c:255 if c else 0)
        return im.crop(im.getbbox())
    for ending in (a for a in items if "/animacoes/explosao-1-chr-0" in a["id"]):
        left=spark["details"]["frame_ids"];right=ending["details"]["frame_ids"]
        assert len(left)==len(right)==4
        pixels=[]
        for l,r in zip(left,right):
            x,y=outline(index[l]),outline(index[r])
            assert x.size==y.size and x.tobytes()==y.tobytes()
            pixels.append(x.histogram()[255])
        match(spark,ending,"Faísca de impacto · quatro quadros","ADAPTED","alta",
              "O tipo 0x33 aparece quando uma peça sofre dano no Gradius 2 do MSX. Em Gradius do NES, a animação de explosão usa a sequência 0x29–0x2C. As quatro silhuetas coincidem pixel por pixel na mesma ordem. As cores diferem.",
              {"msx_frames":left,"nes_frames":right,"foreground_pixels_per_frame":pixels,"scope":"forma e ordem da animação de efeito"})
    fonts=defaultdict(list)
    for a in items:
        if a["role"]=="font.glyph":fonts[a["group"]].append(a)
    for ch,variants in fonts.items():
        for a in (i for i in variants if rows[i["rom"]]["platform"]=="MSX"):
            for z in (i for i in variants if rows[i["rom"]]["platform"]=="NES"):
                same=a["sha256"]==z["sha256"]
                match(a,z,"Glifo "+ch,"EXACT" if same else "ADAPTED","alta",
                      "A letra e sua máscara de tinta no tamanho nativo coincidem pixel por pixel." if same else
                      "Os alfabetos dos dois jogos atribuem este caractere à mesma letra. As máscaras diferem no desenho ou nas dimensões.",
                      {"character":ch,"native_masks_equal":same,"scope":"forma tipográfica"})
    phrases=defaultdict(list)
    for a in items:
        if a["category"]!="textos" or not a["file"].endswith(".txt"):continue
        for ln in set((ROOT/a["file"]).read_text(encoding="utf8").splitlines()):
            key=" ".join(ln.upper().split())
            if len(key)>=4 and key.isascii() and all(c.isalnum() or c in " .!?-" for c in key):phrases[key].append(a)
    for txt,g in phrases.items():
        for a in g:
            if rows[a["rom"]]["platform"]!="MSX":continue
            for b in g:
                if rows[b["rom"]]["platform"]=="NES":
                    match(a,b,txt,"EXACT","alta","Linha textual idêntica após normalização de caixa e espaços.",{"line":txt})
    musical(rows,items,match)
    from asset_full_scores import build as compare_full_scores
    compare_full_scores(rows,items,index,match)
    from asset_rhythm_matches import build as compare_rhythms
    compare_rhythms(rows,items,index,matches,match)
    publish(rows, items, index, matches, shape_report)

def publish(rows, items, index, matches, shape_report):
    csvfile(HERE/"assets-da-rom.csv",["Plataforma","Jogo","Revisão","ROM_SHA256","Categoria","ID","Nome","Arquivo","SHA256_do_arquivo","Origem_JSON"],
        ((rows[a["rom"]]["platform"],rows[a["rom"]]["game"],rows[a["rom"]]["name"],rows[a["rom"]]["sha256"],a["category"],a["id"],a["name"],a["file"],a["sha256"],json.dumps(a["source"],ensure_ascii=False,separators=(",",":"))) for a in items))
    matches.sort(key=lambda m:(m["msx"],m["nes"],m["label"]))
    from asset_catalog_sqlite import build as write_sqlite
    write_sqlite(rows,items,matches)
    dump(HERE/"assets-em-comum.json",matches)
    csvfile(HERE/"assets-em-comum.csv",["ID_MSX","ID_NES","Elemento","Relação","Confiança","Evidência","Detalhes_JSON"],
            ((m["msx"],m["nes"],m["label"],m["classification"],m["confidence"],m["evidence"],json.dumps(m["detail"],ensure_ascii=False)) for m in matches))
    display_names = {key: row.get("display_name", row["name"]) for key, row in rows.items()}
    catalog=[(rows[a["rom"]]["platform"],display_names[a["rom"]],a["category"],a["name"],"../"+a["file"],a["id"],"../"+rel(base(rows[a["rom"]])/"AssetsROM"/a["rom"]/"lista.json")) for a in items]
    visual_rank={"naves":0,"cenas":1,"chefes":2,"telas":3,"tiros":4,"cenarios":5,"animacoes":6,"audio":7,"inimigos":8,"powerups":9}
    highlights={"normal-0","postura-00","estado-0-0","ficha-01-chr-0","historia-03-en","tipo-1-fase-1","credito-03","final-cenario","final-cartela","introducao-01","titulo","titulo-japones","titulo-internacional","cerebro-final"}
    catalog.sort(key=lambda a:(a[5].rsplit("/",1)[-1] not in highlights,visual_rank.get(a[2],30),a[0],a[1],a[5]))
    connection=defaultdict(set)
    for m in matches:
        for a in [m["msx"],m["nes"],*m["detail"].get("msx_aliases",[]),*m["detail"].get("nes_aliases",[])]:connection[a].add(m["classification"])
    csvfile(HERE/"estado-por-asset.csv",["ID","ROM","Categoria","Classificações documentadas","Arquivo"],
            ((a["id"],a["rom"],a["category"],",".join(sorted(connection[a["id"]])) or "UNCERTAIN",a["file"]) for a in items))
    pairs=[(m["label"],m["classification"],m["evidence"],"../"+index[m["msx"]]["file"],"../"+index[m["nes"]]["file"],display_names[index[m["msx"]]["rom"]],display_names[index[m["nes"]]["rom"]]) for m in matches]
    def pair_rank(p):
        label=p[0]
        if label.startswith(("Big Core","Cérebro de Salamander","Chefe esférico")):return (-2,label)
        if label.startswith("Faísca"):return (-1,label)
        if label.startswith("Nave"):return (0,label)
        if label.startswith("Frase musical"):return (1,-int(label.split("·")[1].strip().split()[0]))
        if label.startswith("Míssil"):return (2,label)
        if label.startswith("Option"):return (3,label)
        if label.startswith("Glifo") and p[1]=="EXACT":return (4,label)
        return (5,label)
    pairs.sort(key=pair_rank)
    esc=lambda val:json.dumps(val,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    doc=(ROOT/"tools/asset_gallery.html").read_text(encoding="utf8")
    write(HERE/"assets-da-rom.html",doc.replace("/*CATALOG*/[]",esc(catalog)).replace("/*MATCHES*/[]",esc(pairs)).replace("/*ROMS*/[]",esc(list(display_names.values()))))
    body=["# Assets extraídos das ROMs","",f"{len(rows)} cartuchos. Cada linha identifica um arquivo, sua revisão e seus dados de origem. Uma imagem de mapa e sua grade JSON são dois arquivos da mesma fase.",
          "","[Catálogo visual](assets-da-rom.html) · [Inventário CSV](assets-da-rom.csv) · [Correspondências CSV](assets-em-comum.csv) · [Correspondências JSON](assets-em-comum.json)","","| Cartucho | Arquivos | Índice |","|---|---:|---|"]
    for r in rows.values():
        f=base(r)/"AssetsROM"/r["id"]/"lista.json"
        body.append(f"| {display_names[r['id']]} | {sum(a['rom']==r['id'] for a in items)} | [Origem e endereços](../{rel(f)}) |")
    body.extend(["","Os metasprites são fichas compostas. Cada ficha pode apresentar aparências diferentes conforme o banco gráfico. As partituras registram os dados por canal. Os arquivos MIDI transcrevem as notas. Os mapas de Gradius II e Salamander/Life Force do NES seguem a ordem de páginas registrada na ROM. Gradius II oferece ainda 158 páginas e sete panoramas que incorporam as trocas imediatas de banco e cor identificadas nos 62 eventos de posição da câmera.",
                  "","As relações musicais apontam para passagens com intervalos e durações proporcionais. O endereço de partida no canal e a transposição constam no JSON. As imagens de Option são relacionadas no nível do ciclo de animação.",
                  "","A identificação nominal das fichas de inimigos e chefes, a evolução quadro a quadro de bancos e paletas e a remontagem de todas as cenas quadro a quadro continuam parciais. Um arquivo sem correspondência publicada fica em aberto."])
    counts=Counter(a["category"] for a in items)
    coverage=Counter(m["classification"] for m in matches)
    grouped=Counter(rows[a["rom"]]["platform"] for a in items)
    bounds={"cartridges":len(rows),"files_by_platform":dict(grouped),"files_by_category":dict(counts),
            "relations_by_classification":dict(coverage),"compared_files_with_evidence":sum(bool(connection[a["id"]]) for a in items),
            "all_catalogued_files":len(items),"classification_without_evidence":"UNCERTAIN"}
    dump(HERE/"contagem-assets.json",bounds)
    body.extend(["","## O que já se pode conferir","",
        "[Galeria de chefes e inimigos](inimigos-e-chefes.html) · [Catálogo de percussão](percussao.html) · [Correspondências dos chefes](chefes-msx-nes.png) · [Verificação da reconstrução](verificacao-chefes.json)","",
        "![Big Core e cérebro de Salamander nas duas plataformas](chefes-msx-nes.png)","",
        "O Big Core de Gradius tem quatro canhões, uma barreira e um núcleo nas duas plataformas. O cérebro da primeira fase de Salamander surge ao longo de 704 atualizações da imagem nas quatro edições de NES. O olho e o início do movimento do tentáculo têm desenhos próprios no MSX.","",
        "![Quatro formas de moai nas duas plataformas](moais-msx-nes.png)","",
        "A terceira fase de Gradius no MSX coloca 44 estátuas pelo roteiro do cartucho. O panorama reúne os 432 passos de coluna até o segundo limite de rolagem. Cada uma das quatro formas tem imagens de boca fechada, boca aberta e destruição. [Panorama da fase](../BaseMSX/AssetsROM/msx-gradius-3210f8a0f2309dd4/cenarios/fase-03-moais.png).","",
        "![Ave de fogo na primeira fase de Nemesis 3 e Gradius II](ave-de-fogo-msx-nes.png)","",
        "![Cenas e naves remontadas](assets-remontados.png)","",
        "O canal de Salamander no MSX e o de Life Force nos EUA compartilham uma frase de 200 notas. "
        "A versão do NES está uma oitava acima. [MSX](salamander-200-notas-msx.wav) · [NES](salamander-200-notas-nes.wav) · [Notas e posições](salamander-200-notas.json)","",
        "![Nave, tiros e Option nos cartuchos de Gradius](gradius-armas-msx-nes.png)","",
        "![Os quatro quadros da faísca nos dois cartuchos](impacto-msx-nes.png)","",
        "![Salamander · as duas naves e a formação combinada](salamander-naves-msx-nes.png)","",
        "![Os 36 indicadores de equipamento do Nemesis 3 no MSX](nemesis3-equipamentos.png)","",
        "Em Salamander, cada ROM seleciona a postura de acordo com o eixo da fase e o jogador. No MSX, o encontro das duas naves também ativa uma formação de quatro sprites. "
        "As duas plataformas têm animações próprias para a destruição das naves.","",
        f'O confronto das naves, tiros, satélites, inimigos, chefes, cápsulas e efeitos cobriu {shape_report["all_nonempty_cross_pairs_tested"]} pares de imagens não vazias. Foram encontradas {shape_report["classes_with_a_counterpart"]} formas com uma contraparte no tamanho nativo, contando os espelhamentos. [Formas por cartucho](formas-em-comum.json) · [Pares e critérios de cor](formas-em-comum.csv).',"",
        "Em Salamander do MSX, os oito encontros das seis primeiras fases apontam para os descritores de desenho pelo banco 1. O núcleo da fase secreta usa outra tabela e padrões do segundo cartucho, Gradius 2. O catálogo registra as duas origens.","",
        "Em Nemesis 3, as 30 ilustrações da abertura têm posição e duração próprias. As camadas de texto mantêm a geometria e os glifos do japonês e do inglês. Em Salamander do Famicom, as tabelas do encerramento selecionam quatro apresentações do piloto e a lista de créditos com rolagem.","",
        "No Gradius japonês, a sequência de frases do encerramento depende da volta. A edição japonesa ArchiMENdes Hen tem um texto promocional em quatro linhas. Os índices dos glifos e os endereços das frases constam no catálogo de cada cartucho.","",
        "As audições das partituras sintetizam as notas e pausas. Os comandos de envelope, modulação e percussão estão nos dados por canal. "
        "Gradius II do Famicom também contém 14 amostras de um bit, de 0x88 a 0x95, com quatro parâmetros por entrada. "
        "A cópia .dmc e o WAV de cada entrada preservam inclusive os trechos sobrepostos. Os pedidos 0x8D a 0x92 vêm das seis posições do medidor de equipamento. "
        "[Ouvir a seleção de Missile](../BaseNES/AssetsROM/nes-gradius2-0f0990bb5410ce29/audio/dmc-8e.wav).","",
        "[Ouvir a partitura completa de três vozes de Gradius no MSX e no NES e conferir as notas nas quatro edições](partituras-completas.html).","",
        "A bateria foi separada em golpes individuais e sequências. Em Gradius II do Famicom, um mesmo golpe pode acionar ruído e DMC. A comparação alinha a percussão pela primeira nota de cada trecho melódico. [Ouvir o trecho no Salamander do MSX](ritmo-192-notas-msx.wav) · [Ouvir a mesma passagem em Gradius II do Famicom](ritmo-192-notas-nes.wav) · [Comparar os ataques por tick](comparacao-percussao.json).","",
        "Em Gradius do MSX, o encerramento varia com a volta e a região da máquina. [Ver a escrita da quinta volta japonesa](../BaseMSX/AssetsROM/msx-gradius-3210f8a0f2309dd4/animacoes/volta-5-japones.png) · [Ver a quinta volta internacional](../BaseMSX/AssetsROM/msx-gradius-3210f8a0f2309dd4/animacoes/volta-5-internacional.png).","",
        "Em Salamander do MSX, nove faixas de caracteres e 28 peças de sprite formam o título. [Ver a montagem, os três modos e os títulos de NES](abertura-salamander.html).","",
        "[Comparar o núcleo e os braços da fase 6 do MSX com os da fase 5 do NES, incluindo a articulação, a mira e as formações](tentaculos-gradius.html).","",
        "Os esquadrões de Gradius usam tabelas de desenho, direção e duração diferentes conforme o inimigo. [Comparar as animações e abrir os roteiros de cada fase](esquadroes.html).","",
        "As 1.155 entradas de formação das sete fases de Gradius II do Famicom apontam para desenhos, mudanças de cenário ou objetos lançados. [Ver os quadros, posições e seletores das formações](formacoes-gradius-ii.html) · [Verificação independente das peças e dos bancos de CHR](verificacao-formacoes-gradius-ii.json).","",
        "[Ver os dois finais de Salamander no MSX, os diálogos bilíngues, a passagem das duas naves e o planeta no NES](finais-salamander-msx.html).","",
        "[Ver as 94 entradas da fase de fogo em cada ROM, a serpente de oito partes e o dragão](fase-de-fogo-salamander.html).","",
        "[Ouvir as opções do SOUND MODE de Gradius II e ver os nomes dados pelo cartucho](modo-de-som-gradius-ii.html).","",
        "[Ver os arcos de fogo da terceira fase de Salamander e Life Force, os 23 quadros de cada lado e seus gatilhos](erupcoes-salamander.html).","",
        "Na sexta fase de Salamander e Life Force, 344 entradas da edição japonesa e 340 de cada edição ocidental apontam para os desenhos de 13 tipos de objeto. Os três estados do núcleo vêm de pacotes para a PPU. A serpente tem oito partes na edição japonesa e sete nas ocidentais. [Ver a sala, a órbita inteira e o globo de MSX](chefe-final-salamander.html).","",
        "[Comparar dez cenários de Gradius e Salamander com os panoramas e as grades originais de cada edição](mapas-diretos-msx-nes.html).","",
        "[Ver as 365 posições de torreta do Gradius 2 de MSX, os desenhos por ângulo e a mira da torre de Gradius II do Famicom](torretas-gradius2-msx-nes.html).","",
        "Nemesis 3 tem dez programas de animação de cenário e 221 aparições na tabela de torretas do banco 6. [Ver os cenários em movimento e as torretas das duas plataformas](nemesis3-cenarios-torretas.html) · [Verificação dos quadros e das posições](verificacao-nemesis3-cenarios-torretas.json).","",
        "Em Salamander do MSX, as duas listas de encontros ligam os objetos das sete fases às suas peças ou matrizes de caracteres. No NES, as estátuas de cenário da última fase têm 13 posições e três cabeças móveis em cada edição. [Ver os desenhos, as animações e os locais das estátuas](encontros-salamander.html).","",
        "[Banco SQLite dos assets e das correspondências](assets-da-rom.sqlite) · [Estado de cada arquivo nas duas direções](estado-por-asset.csv) · [Contagem por categoria](contagem-assets.json) · [Verificação dos arquivos](verificacao-assets.json)","",
        "Para repetir a extração com o Python da pasta do projeto, execute no PowerShell "
        +chr(96)+".\\vendor\\python\\python.exe tools/extrair_assets_rom.py"+chr(96)+"."])
    write(HERE/"assets-da-rom.md","\n".join(body)+"\n")
    print("Arquivos",len(items),"relações",len(matches),Counter(m["classification"] for m in matches),flush=True)

if __name__=="__main__":build()

