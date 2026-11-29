"""Amostras de vídeo durante a construção da primeira página, antes de a câmera iniciar a rolagem."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from common import ROOT,base,dump,launch,os,read,rel,sha,write
from mesen_isolated import executable
from terrain_trace import options,rows,stages

def run(task):
    r,s=task;d=base(r)/"Validation"/r["id"]/f"early-{s+1:02d}";d.mkdir(parents=True,exist_ok=True)
    main=(ROOT/"tools/terrain_trace.lua").read_text("utf8").replace("frame>=550 and frame%96==0","frame>=195 and frame%3==0")
    cfg=dict(zip("READER ORDERZP SELECTOR PAGE SUB MODE GUARD THLO THHI".split(),options(r)),SLOT=s,LIMIT=920)
    defs="\n".join(f"local {k}={v}" for k,v in cfg.items())+"\nlocal G2="+("true" if r["game"]=="gradius2" else "false")+"\n"
    fingerprint=sha((main+defs+r["sha256"]).encode());done=d/"capture.json"
    if done.exists() and read(done)["signature"]==fingerprint:return
    script=d/"session.lua";write(script,"local OUT=[["+d.as_posix()+"]]\n"+defs+main)
    with executable() as exe:
        launch([exe,"--testRunner","--enableStdout","--doNotSaveSettings","--timeout=100",script,ROOT/r["rom"]],env=dict(os.environ,DOTNET_BUNDLE_EXTRACT_BASE_DIR=str(ROOT/"cache/dotnet")),timeout=130,log=ROOT/"logs"/f"early-{r['id']}-{s}.log")
    valid=[line for line in rows(d/"order.tsv") if int(line["stage"])==s];assert valid
    dump(done,{"rom_id":r["id"],"stage":s+1,"signature":fingerprint,"order":rel(d/"order.tsv"),"profiles":rel(d/"profiles.tsv"),"sample_interval":3,"frames":920})
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--jobs",type=int,default=4);a=p.parse_args()
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:list(ex.map(run,stages()))
