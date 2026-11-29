"""Repetição de uma partida por plataforma com o mesmo roteiro em um processo novo."""
from common import *
from capture import record
def main():
    checks=[]
    for pl in ("MSX","NES"):
        r=next(x for x in corpus() if x["platform"]==pl and x["game"]=="gradius");area=base(r)/"Validation"/r["id"]
        record((r,3600,"repeat-baseline"));a=area/"partida";b=area/"repeat-baseline"
        exts=("ram","vram","vdp") if pl=="MSX" else ("ram","ppu","oam")
        fs=[p for p in sorted(a.iterdir()) if p.is_file() and (p.suffix[1:] in exts or p.name in ("apu.bin","psg.bin","prg.cdl"))]
        diff=[]
        for p in fs:
            out=b/p.name
            if not out.is_file() or file_sha(out)!=file_sha(p):diff.append(p.name)
        result={"rom_id":r["id"],"files_compared":len(fs),"different":diff,"match_fraction":(len(fs)-len(diff))/len(fs),"first":rel(a),"second":rel(b)}
        checks.append(result)
    dump(ROOT/"checkpoints/reproducibilidade.json",checks);print(checks,flush=True)
if __name__=="__main__":main()
