"""Aciona o autoteste embutido de Gradius por controle e registra os dois ramos de resultado."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from common import ROOT,base,corpus,dump,launch,os,read,rel,sha,write
from mesen_isolated import executable

def capture(task):
    r,alter=task
    d=base(r)/"Validation"/r["id"]/("autoteste-condicional" if alter else "autoteste")
    d.mkdir(parents=True,exist_ok=True)
    raw=(ROOT/r["rom"]).read_bytes();prg=raw[r["prg_start"]:r["prg_start"]+r["prg_size"]]
    addresses={}
    for tag,needle in [("GATE","a50729c0c9c0f0"),("VERIFY","a202b5a8dd"),("DISPLAY","a9098d0120")]:
        sig=bytes.fromhex(needle);assert prg.count(sig)==1;addresses[tag]=0x8000+prg.index(sig)
    offset=addresses["VERIFY"]-0x8000+5
    addresses["EXPECTED"]=int.from_bytes(prg[offset:offset+2],"little")
    defaults=dict(**addresses,ALTER=int(alter));defs="\n".join(f"local {k}={v}" for k,v in defaults.items())+"\n"
    lua=ROOT/"tools/classic_selftest.lua";fingerprint=sha(lua.read_bytes()+defs.encode()+r["sha256"].encode());flag=d/"captura.json"
    if flag.exists() and read(flag)["signature"]==fingerprint:return
    p=d/"session.lua";write(p,"local OUT=[["+d.as_posix()+"]]\n"+defs+lua.read_text(encoding="utf-8"))
    with executable() as exe:
        launch([exe,"--testRunner","--enableStdout","--doNotSaveSettings","--timeout=65",p,ROOT/r["rom"]],timeout=85,
               env=dict(os.environ,DOTNET_BUNDLE_EXTRACT_BASE_DIR=str(ROOT/"cache/dotnet")),log=ROOT/"logs"/f"autoteste-{r['id']}-{int(alter)}.log")
    with (d/"diagnostico.tsv").open() as f:rows=list(csv.DictReader(f,delimiter="\t"))
    assert rows and rows[-1]["kind"]=="captura",(r["name"],rows[:3])
    rawppu=(d/"diagnostico.ppu").read_bytes();assert len(rawppu)==16384
    last=rows[-1]
    dump(flag,dict(rom_id=r["id"],signature=fingerprint,controls="A e B no primeiro controle desde o reset",altered=alter,
                   RAM_stimulus="Dois acumuladores de soma em RAM, ajustados para produzir o ramo oposto de cada comparação" if alter else None,CPU=addresses,
                   sequence=rel(d/"diagnostico.tsv"),image=rel(d/"diagnostico.png"),ppu=rel(d/"diagnostico.ppu"),ram=rel(d/"diagnostico.ram"),
                   background_CHR_file=r["chr_start"]+int(last["ppu_bank"]),words=[rawppu[a:a+11].hex() for a in (0x2248,0x2208)]))
    print(r['name'],alter,last,flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--jobs",type=int,default=4);a=p.parse_args()
    tasks=[(r,v) for r in corpus() if r["platform"]=="NES" and r["game"]=="gradius" for v in (False,True)]
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:list(ex.map(capture,tasks))
