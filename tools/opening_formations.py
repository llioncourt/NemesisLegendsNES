"""Verifica as duas curvas de entrada pelo código de movimento dos inimigos, antes de alinhar formações."""
from common import ROOT,base,corpus,dump,read,rel
from msx_wave_tables import cpu_image
from native_waves import execute
from py65.devices.mpu6502 import MPU

def behavior():
    classic=next(r for r in corpus() if r["platform"]=="MSX" and r["game"]=="gradius")
    raw=(ROOT/classic["rom"]).read_bytes();cpu=cpu_image(raw);cpu.carga(raw[3*8192:4*8192],0xa000)
    cpu.ix=0xe300;ms=[]
    for y in (8,152):
        for x in (180,90):
            cpu.mem[0xe300:0xe320]=bytes(32);cpu.mem[0xe304]=y;cpu.mem[0xe306]=x;cpu.corre(0xa8cb,250)
            vy=int.from_bytes(cpu.mem[0xe307:0xe309],"little",signed=True);vx=int.from_bytes(cpu.mem[0xe309:0xe30b],"little",signed=True)
            assert (cpu.mem[0xe301],vy,vx)==((0,0,0) if x==180 else (1,1024 if y==8 else -1024,1024))
            ms.append(dict(x=x,y=y,next_state=cpu.mem[0xe301],vertical_velocity_8_8=vy,horizontal_velocity_8_8=vx))
    mindex=read(base(classic)/"Entities/Enemies"/classic["id"]/"actor-types.json")
    entity=next(x for x in mindex if x["type_byte"]==2);assert entity["update_entry_cpu"]==0xa8b2
    res={"MSX":{"rom_id":classic["id"],"entity":entity["id"],"handler":0xa8b2,"test_cpu":0xa8cb,"rom_offset":3*8192+0x8cb,"transitions":ms,"trajectories":entity["trajectories"]},"NES":[]}
    for r in corpus():
        if r["platform"]!="NES" or r["game"]!="gradius":continue
        raw=(ROOT/r["rom"]).read_bytes();off=r["prg_start"];prg=raw[off:off+r["prg_size"]]
        seq=bytes.fromhex("c960b012a9409d6c04bd2c03c9809003fe8c04fe8c0460")
        assert prg.count(seq)==1;pc=32768+prg.index(seq)
        cases=[]
        for y in (42,160):
            for x in (180,90):
                mem=bytearray(65536);mem[32768:]=prg;c=MPU(memory=mem);c.a=x;c.x=0;mem[0x32c]=y;mem[0x36c]=x;mem[0x320]=96
                execute(c,pc,{})
                state=mem[0x48c];assert state==(0 if x>=96 else 1 if y<128 else 2)
                if state:
                    execute(c,pc+(0xb0e9-0xb0d2 if state==1 else 0xb0fa-0xb0d2),{})
                    assert mem[0x32c]==y+(2 if state==1 else -2) and mem[0x36c]==x+1
                cases.append(dict(x=x,y=y,next_state=state,x_after_first_curve_step=mem[0x36c],y_after_first_curve_step=mem[0x32c]))
        res["NES"].append(dict(rom_id=r["id"],entity=r["id"]+":enemy-type:05",test_cpu=pc,rom_offset=off+pc-32768,transitions=cases))
    dump(ROOT/"Comparacao/curvas-de-entrada.json",res)
    return res

def relations(ledger,msx,roms,valid_stage):
    signature=behavior();pairs=[];mr=signature["MSX"]["rom_id"];stages=sorted(set(a['stage'] for a in msx if a['rom_id']==mr))
    for s in stages:
        m=sorted((a for a in msx if a['rom_id']==mr and a["stage"]==s and a["kind"]=="group"),key=lambda a:a["frame"])
        if len(m)<2:continue
        for r in roms:
            if r['platform']!='NES' or r['game']!='gradius':continue
            dest=[k[1] for k,v in valid_stage.items() if k[0]==r["id"] and (mr,s) in v]
            if len(dest)!=1:continue
            n=[k for k in ledger if k["rom_id"]==r["id"] and k["stage"]==dest[0]]
            if not n:continue
            first=m[0];target=n[0]
            if (first["type"]==2 and m[1]["type"]!=2 and first["cross"]<96 and len(first["live"])==6 and
                target["type"]==5 and target["mode"]=="formation" and target["order"]==0 and target["cross"]<120 and
                target["complete_in_route"] and all(v["x"]==240 for v in first["live"]) and
                all(v[2]==240 and v[3]==target["cross"] for v in target["controlled_members"])):
                pairs.append(dict(msx=[first["id"]],nes=[target["id"]],stage_msx=s,stage_nes=dest[0],rom_nes=r["id"],
                      classification="ADAPTED",confidence=.95,relation_kind="first_upper_formation",
                      evidence={"movement":"Comparacao/curvas-de-entrada.json","stage":"Comparacao/fases-identificadas.json",
                                "MSX":[first["trace"],first["group_line"],[v["line"] for v in first["live"]]],
                                "NES":[target["trace"],target["route"][0],target["members_trace"]],
                                "next_MSX_type":m[1]["type"],"next_NES_type":n[1]["type"]},
                      preserved="A primeira formação na área homóloga entra pelo alto à direita, avança em linha reta e curva para o centro.",
                      changed="O grupo muda de altura e quantidade de membros. O roteiro da segunda onda diverge.",
                      reason="A primeira entrada em ambas as listas tem o mesmo papel e lado de entrada. Os membros, o ramo de mudança de direção nas duas CPUs e a identificação independente da fase confirmam esta onda. A segunda entrada do MSX usa outro tipo."))
            for i in range(0,min(len(m),len(n))-1,2):
                a=m[i:i+2];b=n[i:i+2]
                if any(x["type"]!=2 or len(x["live"])!=6 for x in a):break
                if any(x["type"]!=5 or x["mode"]!="formation" or not x["complete_in_route"] for x in b):break
                if i and (a[0]["scroll_px"]-m[i-1]["scroll_px"]!=64 or b[0]["scroll_px"]-n[i-1]["scroll_px"]!=64):break
                if a[1]["scroll_px"]-a[0]["scroll_px"]!=64 or b[1]["scroll_px"]-b[0]["scroll_px"]!=64:break
                if not (a[0]["cross"]<96<=a[1]["cross"] or a[1]["cross"]<96<=a[0]["cross"]):break
                if not (b[0]["cross"]<120<=b[1]["cross"] or b[1]["cross"]<120<=b[0]["cross"]):break
                if any(any(k["x"]!=240 for k in x["live"]) for x in a):break
                if any(x["controlled_members"][0][2]!=240 for x in b):break
                pairs.append(dict(msx=[x["id"] for x in a],nes=[x["id"] for x in b],stage_msx=s,stage_nes=dest[0],
                      rom_nes=r["id"],classification="ADAPTED",confidence=.94,sequence_pair=1+i//2,
                      evidence={"movement":"Comparacao/curvas-de-entrada.json","stage":"Comparacao/fases-identificadas.json",
                                "MSX":[[x["trace"],x["group_line"],[y["line"] for y in x["live"]]] for x in a],
                                "NES":[[x["trace"],x["route"][0],x["members_trace"]] for x in b]},
                      preserved="Na abertura da fase homóloga, duas formações sucessivas entram pela direita, alternam altura a cada 64 pixels e curvam em direção ao centro conforme o lado de entrada.",
                      changed="O tamanho da formação, as alturas exatas, o intervalo entre os membros e o percurso após a primeira curva variam.",
                      reason="O par ocupa o mesmo ponto da sequência a partir da primeira onda. A leitura dos descritores, os slots da partida e o teste independente dos dois ramos de movimento confirmam a adaptação do par." ))
    return pairs
