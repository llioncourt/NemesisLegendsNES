"""Estruturas lógicas e narrativas lidas na revisão referenciada."""
from collections import defaultdict
from PIL import Image
from common import *
from msx import initialize
import re

def extract(r):
    raw,pkg=initialize(r);import paginas
    from graphics import sprite_records
    rid=r["id"];b=base(r);game=r["game"];directory=b/"ReverseEngineering"/rid
    def span(bank,addr,size):
        off=8192*bank+addr-paginas.ORG[bank]
        assert 8192*bank<=off and off+size<=8192*(bank+1)
        return {"bank":bank,"cpu":addr,"offset":off,"bytes_hex":raw[off:off+size].hex()}
    def data(bank,addr,n):return bytes.fromhex(span(bank,addr,n)["bytes_hex"])
    def word(bank,addr):return int.from_bytes(data(bank,addr,2),"little")
    hidden=[];mechanics=[];ships=[];texts=[]
    def unit(kind,code,name,**kwargs):return dict(id=f"{rid}:{kind}:{code}",rom_id=rid,category=kind,name=name,**kwargs)
    if game=="gradius":
        import graficos as g
        img=b/"Graphics/UI"/rid/"hud.png";g.dibuja_pantalla(g.pantalla_del_marcador(raw)).save(img)
        frames=[];appearance=None
        for p in sorted((b/"Validation"/rid/"partida").glob("*.ram")):
            ram=p.read_bytes();v=p.with_suffix(".vram").read_bytes();regs=p.with_suffix(".vdp").read_bytes()
            if ram[0xe200]!=1:continue
            x,y=ram[0xe206],1+ram[0xe204]
            required={(ram[0xe207],ram[0xe208]&15),(ram[0xe209],ram[0xe20a]&15)}
            found={}
            for part,pix in sprite_records(v,regs,None,True):
                key=part["tile"],part["attribute"]&15
                if (part["x"],part["y"])==(x,y) and key in required:found.setdefault(key,Image.fromarray(pix))
            if len(found)==len(required)==2:
                frames.append(rel(p))
                if appearance is None:
                    image=Image.new("RGBA",next(iter(found.values())).size)
                    for z in reversed(list(found.values())):image.alpha_composite(z)
                    path=b/"Entities/Player"/rid/"ship-verified.png";image.save(path);appearance=rel(path)
        ships.append(unit("player","1","Vic Viper",image=appearance,sources=[span(2,0x9955,24),span(2,0x99e3,66)],ram_xy=[0xe206,0xe204],speed_table=span(2,0x9b0d,64),screen_x_limits=[8,216],oam_verified_frames=frames))
    elif game=="gradius2":
        import objetos as o
        ships.append(unit("player","1","Metalion",image=rel(b/"Entities/Player"/rid/"ships.png"),sources=[span(3,0xa889,12),span(3,0xa895,24),span(3,0xa8ad,24)],status_ram=0xe400,forms=["normal","estado 2","R.DRILL"],tilt_input=True))
        bosses=[]
        for typ,descriptor,stages,body,shield,core,dy,dx,dx2,hp,cite in o.JEFES:
            source=span(11,descriptor,10);assert list(bytes.fromhex(source["bytes_hex"])[7:])==[body,shield,core]
            stages_use=[s for s in stages];files=[rel(b/"Entities/Bosses"/rid/f"jefe_t{typ}_f{s:02d}.png") for s in stages_use]
            bosses.append(unit("boss",typ,f"Chefe tipo {typ}",file_source=source,stage_indices=stages_use,images=files,image=files[0],parts=[body,shield,core],relative_y_x=[dy,dx,dx2],hp_counter_initial=hp,hits_to_deplete=hp+1,behavior_cpu=cite,damage_handler="p02:91F2"))
        dump(b/"Entities/Bosses"/rid/"bosses.json",bosses)
        for n,(a,handler,name,effect) in enumerate([(0xbeaa,0xbdd8,"LARS18TH","Completa o medidor e equipa armas e opções"),(0xbeac,0xbe87,"NEMESIS","Avança uma fase"),(0xbeae,0xbe90,"METALION","Invulnerabilidade por 30 ciclos de 32 quadros")]):
            p=word(3,a);v=data(3,p,len(name)+1);assert v==name.encode()+b"\r"
            hidden.append(unit("hidden",n,name,effect=effect,condition="Outro slot com Q*bert e palavra inserida na pausa",source=span(3,p,len(v)),handler=span(3,handler,14),comparison_scope="efeito por análise do código"))
    elif game=="nemesis3":
        import nave
        pose=[]
        for label,resource,states in nave.ESTADOS:
            pose.append({"label_es":label,"pattern_stream":span(14,resource,6),"frames":[span(4,p+8*tilt,8) for p in states for tilt in range(3)]})
        ships.append(unit("player","ships","Naves selecionáveis",image=rel(b/"Entities/Player"/rid/"ships.png"),poses=pose,sources=[span(4,0x8091,12)]))
        for stage in range(1,12):
            at=word(19,0xa3c8+2*stage);i=0
            while word(19,at)!=65535:
                v=data(19,at,4);t=v[2]>>4
                hidden.append(unit("hidden",f"{stage}-{i}",f"Entrada secreta • fase {stage}",stage=stage,scroll=int.from_bytes(v[:2],"little"),variant=v[2]&15,entrance_type=t,y=v[3],source=span(19,at,4),reader=span(2,0x80ed,24),trigger="Semente RAM E381 seleciona a variante. A nave cruza a célula, rotina p02:812D.",reward="arma secreta" if 1<=t<=5 else {8:"marca da fase 5",9:"marca da fase 7",10:"marca da fase 8",11:"variante do encerramento",12:"revela as entradas"}.get(t,"indeterminado")));at+=4;i+=1
        mechanics.append(unit("mechanic","progress","Progressão pelo computador de bordo",sources=[span(26,0x7f7a,18),span(26,0x7fc8,32)],ram_marks=[0xe393,0xe394,0xe395],edges=[{"after":9,"missing_flag_returns_to":[5,7,8],"all_marks":10},{"after":11,"ending":True}]))
    else:
        import nave
        poses=[]
        for table,rows in nave.TABLAS:
            for i in range(rows):poses.append(span(9,table+9*i,9))
        ships.append(unit("player","1","Nave do primeiro jogador",image=rel(b/"Entities/Player"/rid/"ships.png"),poses=poses,sources=[span(2,0x82a1,18),span(14,0x95f7,56)],objects_per_pose=2,orientation=["horizontal","vertical"]))
        neighbor=next(a for a in corpus() if a["platform"]=="MSX" and a["game"]=="gradius2")
        scen=b/"Validation"/rid/"stage-7/scenario.json"
        hidden.append(unit("hidden","operation-x","Operation X",sources=[span(0,0x5ba5,32),span(0,0x5bfe,40)],second_cartridge=neighbor["id"],map=rel(b/"Stages/Maps"/rid/"stage-07.png"),scenario=rel(scen),condition="Dados gráficos da fase lidos também do segundo cartucho"))
        import armas
        for i in range(armas.N_PIEZAS):
            loc=word(14,armas.PIEZAS+2*i)
            mechanics.append(unit("weapon-panel",i,f"Peça {i} do medidor",sources=[span(14,armas.PIEZAS+2*i,2),span(14,loc,36)],image=rel(b/"Entities/Weapons"/rid/"piezas.png")))
    src=b/"Text/Original"/rid/"scripts.json"
    if src.exists():
        payload=read(src)["scripts"]
        for i,rec in enumerate(payload):
            if game=="salamander":
                role,idx,addr,words=rec;bank=15;language="ja" if "japones" in role else "en";key=(role.split(",")[0],idx)
                chunks=raw[span(bank,addr,1)["offset"]:];n=chunks.index(255)+1
                rec=unit("text",f"{bank:02x}-{addr:04x}-{i}"," ".join(words).replace("\f"," / "),language=language,table=role,ordinal=idx,group=list(key),source=span(bank,addr,n),unmapped_glyphs=sum(len(re.findall(r"\{[0-9A-F]{2}\}",s)) for s in words),original_cartridge=True)
            else:
                bank,addr,lines=rec;words=[s for vr,s in lines]
                rec=unit("text",f"{bank:02x}-{addr:04x}-{i}"," / ".join(words),language="und",vram_destinations=[vr for vr,s in lines],source=span(bank,addr,3),decoded_chunks=lines,original_cartridge=True)
            texts.append(rec)
    dump(b/"Text/Original"/rid/"dialogue.json",texts)
    if game=="salamander":
        groups=defaultdict(dict)
        for t in texts:groups[tuple(t["group"])][t["language"]]=t["id"]
        dump(b/"Text/Translations"/rid/"official-in-rom.json",[{"paired_original_scripts":x,"table_and_entry":list(k),"provenance":"versões JP e EN armazenadas no próprio cartucho. Mesma entrada lógica nas tabelas correspondentes."} for k,x in groups.items()])
    for folder,name,value in [("HiddenContent","verified.json",hidden),("Mechanics","logic.json",mechanics),("Entities/Player","ships.json",ships)]:dump(b/folder/rid/name,value)
    print(r["game"],len(hidden),len(texts),len(mechanics),flush=True)
if __name__=="__main__":
    if len(sys.argv)>1:
        extract(next(r for r in corpus() if r["platform"]=="MSX" and r["game"]==sys.argv[1]))
    else:
        for r in corpus():
            if r["platform"]=="MSX":print(launch([PY,"-X","utf8",__file__,r["game"]]).decode().strip())
