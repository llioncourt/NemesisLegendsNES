"""Vincula a leitura de páginas de borda a amostras de nametable, CHR e paleta na área de jogo."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from common import ROOT, base, dump, file_sha, launch, os, read, rel, sha, write
from cartridge_terrain import Layout
from terrain_trace import options, rows, stages
from world_raster import HORIZONS
from mesen_isolated import executable

def targets(r,s):
    if r["game"]=="gradius2":
        return [43] if s==5 else []
    last={0:24,1:27,2:23,4:33}.get(s)
    if s==5 and r["id"].endswith("978843308bede6f1"):
        last=47
    return [0,last] if last is not None else [0]

def run(task):
    r,s=task
    pages=targets(r,s)
    if not pages:
        return
    layout=Layout(r,s)
    folder=base(r)/"Validation"/r["id"]
    d=folder/f"page-witness-{s+1:02}"
    d.mkdir(parents=True,exist_ok=True)
    old=[v for v in rows(folder/f"raster-{s+1:02}"/"order.tsv") if int(v["stage"])==s and int(v["order_cpu"])==layout.order]
    natural={int(v["page"]):int(v["frame"]) for v in reversed(old)}
    missing=[p for p in pages if p not in natural]
    assert len(missing)<=1
    assist=missing[0] if missing else -1
    for p in pages:
        assert p<len(layout.seq) and (p in natural or p-1 in natural)
    limit=max(natural.get(p,natural.get(p-1,0)) for p in pages)+850
    names="READER ORDERZP SELECTOR PAGE SUB MODE GUARD THLO THHI".split()
    values=dict(zip(names,options(r)),SLOT=s,ORDER=layout.order,LIMIT=limit,ASSIST=assist,WORLD=0x78 if layout.g2 else 0x45 if layout.jp else 0x44)
    defs="\n".join(f"local {k}={v}" for k,v in values.items())
    defs+="\nlocal G2="+("true" if layout.g2 else "false")+"\nlocal TARGET={"+",".join(f"[{p}]=true" for p in pages)+"}\n"
    controls=(ROOT/"tools/battle_capture.lua").read_text("utf8")
    controls=controls[controls.index("emu.addEventCallback(function()"):controls.index("step:write")]
    template=(ROOT/"tools/page_witness.lua").read_text("utf8").replace("CONTROLS",controls)
    sig=sha((defs+template+r["sha256"]).encode())
    flag=d/"capture.json"
    if flag.exists() and read(flag)["signature"]==sig:
        return
    script=d/"session.lua"
    write(script,"local OUT=[["+d.as_posix()+"]]\n"+defs+template)
    with executable() as exe:
        launch([exe,"--testRunner","--enableStdout","--doNotSaveSettings","--timeout=430",script,ROOT/r["rom"]],env=dict(os.environ,DOTNET_BUNDLE_EXTRACT_BASE_DIR=str(ROOT/"cache/dotnet")),timeout=460,log=ROOT/"logs"/f"page-witness-{r['id']}-{s+1}.log")
    calls=rows(d/"order.tsv");ras=rows(d/"video.tsv")
    assert {int(o["index"]) for o in calls}==set(pages),(r["id"],s,calls)
    for o in calls:
        p=int(o["index"])
        assert int(o["value"])==layout.seq[p] and int(o["prg"])+r["prg_start"]==layout.offset(layout.order+p)
        assert int(o["original"])==(p-1 if p==assist else p)
    files={d/o[n] for o in ras for n in ("profile","nametables","backing")}
    for o in ras:
        assert 80<=int(o["scanline"])<=140 and (d/o["profile"]).stat().st_size==4112 and (d/o["nametables"]).stat().st_size==4096
    dump(flag,{"signature":sig,"rom_id":r["id"],"rom_sha256":r["sha256"],"stage":s+1,"pages":pages,"assisted_page":None if assist<0 else assist,"order_cpu":layout.order,"reader_cpu":values["READER"],"frames":limit,
               "target_reads":calls,"raster_samples":len(ras),"files":{p.name:file_sha(p) for p in sorted(files|{d/"video.tsv",d/"order.tsv"})}})
    print(r["id"],s+1,len(ras),flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("--jobs",type=int,default=4);a.add_argument("--select",default="");a.add_argument("--stage",type=int);args=a.parse_args()
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        list(pool.map(run,[(r,s) for r,s in stages() if args.select in r["id"] and (args.stage is None or args.stage==s+1)]))
