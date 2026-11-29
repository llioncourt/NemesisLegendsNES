"""Evidências de percurso e obstáculos móveis nas sete fases de Gradius de NES."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from common import ROOT,base,corpus,dump,launch,os,read,rel,sha,write
from mesen_isolated import executable

def capture(task,visual=False):
    r,s=task;d=base(r)/"Validation"/r["id"]/(f"cnrom-video-{s+1:02d}" if visual else f"cnrom-{s+1:02d}");d.mkdir(parents=True,exist_ok=True)
    rom=(ROOT/r["rom"]).read_bytes();prg=rom[r["prg_start"]:r["prg_start"]+r["prg_size"]]
    needle=bytes.fromhex("a51bc9819004a9008560a978854ca9028d0001")
    assert prg.count(needle)==1;at=prg.index(needle)
    assert prg[at+36]==0x4c and prg[at+31:at+34]==bytes.fromhex("a9f720")
    increments=[0x8000+i for i in range(len(prg)-2) if prg[i:i+2]==bytes.fromhex("e619")]
    assert len(increments)==2
    lua=ROOT/"tools/cnrom_route.lua";defs=f"local SLOT={s}\nlocal LIMIT=28000\nlocal DEATH={32768+at}\nlocal DEATH_TAIL={32768+at+36}\nlocal ADVANCES={{"+",".join(map(str,increments))+"}\n"
    body=lua.read_text(encoding="utf-8")
    if visual:
        screen=(ROOT/"tools/cnrom_screen.lua").read_text(encoding="utf-8")
        if s==6:
            # The final arena stops right on the page boundary for 458 frames.
            # Use the first stable boss frame while the camera still points at that page.
            import gzip
            import json
            terrain=json.loads(gzip.decompress((base(r)/"Stages/Maps"/r["id"]/"stage-07.json.gz").read_bytes()))
            end=(len(terrain["page_order"])-1)*256
            screen=screen.replace("or px%256<96 then",f"or (px%256<96 and not (px=={end} and rd(0x1b)==130)) then")
        body=body.replace("local protected=",screen+"\nlocal protected=")
        body=body.replace(" local key=state+", " save_camera_page()\n local key=state+")
        body=body.replace("if SLOT==4 and", "if false and SLOT==4 and")
        body=body.replace("log:close();","log:close();pages:close();")
    elif s==4:
        video=(ROOT/"tools/cnrom_arm_video.lua").read_text(encoding="utf-8")
        body=body.replace("local function save(",video+"\nlocal function save(")
        body=body.replace("local log=assert", 'local armvideo=assert(io.open(OUT.."/bracos-video.bin","wb"))\nlocal log=assert')
        body=body.replace("arms:write(string.pack", "armvideo:write(arm_video_sample())\n   arms:write(string.pack")
        body=body.replace("arms:close();","arms:close();armvideo:close();")
    sign=sha((body.encode() if s==4 or visual else lua.read_bytes())+defs.encode()+r["sha256"].encode());flag=d/"percurso.json"
    if flag.exists() and read(flag)["signature"]==sign:return
    cfg=d/"session.lua";write(cfg,"local OUT=[["+d.as_posix()+"]]\n"+defs+body)
    with executable() as exe:
        launch([exe,"--testRunner","--enableStdout","--doNotSaveSettings","--timeout=260",cfg,ROOT/r["rom"]],env=dict(os.environ,DOTNET_BUNDLE_EXTRACT_BASE_DIR=str(ROOT/"cache/dotnet")),timeout=285,log=ROOT/"logs"/f"percurso-{r['id']}-{d.name}.log")
    with (d/"percurso.tsv").open() as f:trace=list(csv.DictReader(f,delimiter="\t"))
    real=[i for i in trace if i["kind"]=="jogo"];done=[i for i in trace if i["kind"]=="mudanca"];assert real and trace[-1]["kind"]=="fim"
    dump(flag,{"rom_id":r["id"],"stage":s+1,"signature":sign,"start":real[0],"transition":done[0] if done else None,"terminal":trace[-1],
               "max_camera_pixels":max(int(i["camera_px"]) for i in trace if i["stage"]==str(s)),"camera":rel(d/"camera.bin"),"events":rel(d/"percurso.tsv"),
               "arms":rel(d/"bracos.bin") if s==4 and not visual else None,"image":rel(d/"termino.png"),"guards":int(trace[-1]["argument"]),
               "inputs":"Seleciona a fase na RAM entre os quadros 97 e 530. Mira vertical e tiro pelo controle. A rotina de morte é executada com reposição de seis bytes da nave no JMP final durante o ensaio."})
    print(r["name"],s+1,done[0]["frame"] if done else "horizonte",flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--jobs",type=int,default=4);p.add_argument("--only",default="");p.add_argument("--video",action="store_true");a=p.parse_args()
    todo=[(r,s) for r in corpus() if r["game"]=="gradius" and r["platform"]=="NES" and a.only in r["id"] for s in range(7)]
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:list(ex.map(lambda job:capture(job,a.video),todo))
