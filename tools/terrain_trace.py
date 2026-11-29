"""Registra banco físico, scroll e padrões de fundo durante a área visível da PPU."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from common import ROOT,base,corpus,dump,file_sha,launch,os,read,rel,sha,write
from mesen_isolated import executable

def options(r):
    if r["game"]=="gradius2":
        return (0xef12,0x32,0x63,0x78,0x77,0x7a,0x4f8,0x3ce,0x3cf)
    if r["region"]=="Japan":
        return (0xdda8,8,0x30,0x4b,0x4a,0x41,0x74,0,0)
    return (0xe065,8,0x30,0x4a,0x49,0x40,0x84,0x4fc,0x4ff)

def stages():
    return [(r,s) for r in corpus() if r["platform"]=="NES" and r["game"]!="gradius"
            for s in range(7 if r["game"]=="gradius2" else 6)]

def dest(r,s):
    return base(r)/"Validation"/r["id"]/f"terrain-{s+1:02d}"

def rows(path):
    with path.open(encoding="ascii") as f: return list(csv.DictReader(f,delimiter="\t"))

def run(r,s,limit):
    d=dest(r,s);d.mkdir(parents=True,exist_ok=True)
    lua=ROOT/"tools/terrain_trace.lua"
    names="READER ORDERZP SELECTOR PAGE SUB MODE GUARD THLO THHI".split()
    setup=dict(zip(names,options(r)),SLOT=s,LIMIT=limit)
    cfg="\n".join("local "+k+"="+str(v) for k,v in setup.items())+"\nlocal G2="+("true" if r["game"]=="gradius2" else "false")+"\n"
    fingerprint=sha(lua.read_bytes()+cfg.encode()+r["sha256"].encode())
    flag=d/"trace.json"
    if flag.exists() and read(flag)["signature"]==fingerprint: return
    script=d/"session.lua";write(script,"local OUT=[["+d.as_posix()+"]]\n"+cfg+lua.read_text(encoding="utf8"))
    with executable() as exe:
        launch([exe,"--testRunner","--enableStdout","--doNotSaveSettings","--timeout=320",script,ROOT/r["rom"]],
               timeout=345,log=ROOT/"logs"/f"terrain-{r['id']}-{s:02d}.log",
               env=dict(os.environ,DOTNET_BUNDLE_EXTRACT_BASE_DIR=str(ROOT/"cache/dotnet")))
    order=rows(d/"order.tsv");profiles=rows(d/"profiles.tsv")
    assert (d/"scroll.bin").stat().st_size==8*limit and order and profiles, (r["id"],s,len(order),len(profiles))
    assert all((d/f"profile-{i['profile']}.bin").stat().st_size==4112 for i in profiles)
    dump(flag,{"signature":fingerprint,"rom_id":r["id"],"sha256":r["sha256"],"stage_zero":s,"frames":limit,
               "control":{"stage_set_in_RAM_frames":[97,530],"protect_player_after":330,"guard_address":setup["GUARD"]},
               "page_reads":rel(d/"order.tsv"),"raster_observations":rel(d/"profiles.tsv"),"scroll":rel(d/"scroll.bin"),
               "scroll_frame_fields_u8":["stage","page","subpage","PPUSCROLL_x","PPUSCROLL_y","rendering_mode","collision_a","collision_b"],
               "observed_pages":sorted({int(i["page"]) for i in order if int(i["stage"])==s}),
               "mid_screen_samples":len(profiles),"profiles":len({i["profile"] for i in profiles})})
    print(r["id"],s,len(order),len(profiles),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--select",default="");p.add_argument("--slot",type=int);p.add_argument("--frames",type=int,default=20000);p.add_argument("--jobs",type=int,default=4);a=p.parse_args()
    tasks=[(r,s) for r,s in stages() if (a.select in r["id"] or a.select=="g2" and r["game"]=="gradius2") and (a.slot is None or s==a.slot)]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:list(pool.map(lambda t:run(*t,a.frames),tasks))
