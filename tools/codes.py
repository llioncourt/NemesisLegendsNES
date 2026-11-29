"""Ensaio A/B de entrada de controle, sem alterar CPU nem RAM."""
from concurrent.futures import ThreadPoolExecutor
from common import *
from mesen_isolated import executable
def test(r):
    rid=r["id"];b=base(r);env=dict(os.environ,DOTNET_BUNDLE_EXTRACT_BASE_DIR=str(ROOT/"cache/dotnet"))
    raw=(ROOT/r["rom"]).read_bytes();classic=bytes.fromhex("08080404020102014080");index=raw.find(classic);life=raw.find(bytes.fromhex("a903acef07f002a91e8534"))
    offsets=[0x0,0x15,0x20,0x32,0x33,0x3b,0x40,0x41,0x44,0x45,0x46] if r["game"]=="gradius" else [0x30,0x31,0x34,0x35,0x66,0x68,0x72,0x07ef,0x50,0x63]
    versions=[]
    for mode in (False,True):
        d=b/"Validation"/rid/("code-positive" if mode else "code-control");d.mkdir(parents=True,exist_ok=True)
        body=(ROOT/"tools/codes.lua").read_text(encoding="utf8")
        fixed=raw[r["chr_start"]-16384:r["chr_start"]];matcher=fixed.find(bytes.fromhex("acee073021a5f529cc"))
        if life>=0 and matcher<0:
            anchor=fixed.find(bytes.fromhex("a5f529cc"));matcher=anchor-5 if anchor>=5 else -1
        src=f"local OUT=[[{d.as_posix()}]]\nlocal CODE={str(mode).lower()}\nlocal FAMILY='{r['game']}'\nlocal MATCHER={hex(0xc000+matcher) if matcher>=0 else 'nil'}\n"+body
        mark=d/"proof.json";sign=sha(src.encode())
        if not mark.exists() or read(mark)["signature"]!=sign:
            write(d/"session.lua",src)
            with executable() as binary:
                launch([binary,"--testRunner","--doNotSaveSettings",d/"session.lua",ROOT/r["rom"]],env=env,timeout=100,log=ROOT/"logs"/(rid+"-"+d.name+".log"))
            dump(mark,{"rom_id":rid,"signature":sign,"buttons":mode,"script":rel(d/"session.lua"),"format":"<I frame + 2048 RAM bytes every 4 frames"})
        buf=(d/"memory.bin").read_bytes();assert len(buf)==256*2052
        versions.append({int.from_bytes(buf[i:i+4],"little"):buf[i+4:i+2052] for i in range(0,len(buf),2052)})
    ctrl,inp=versions
    measures=[]
    for a in offsets:
        diff=[f for f in ctrl if ctrl[f][a]!=inp[f][a]]
        if diff:measures.append({"ram":a,"first_different_frame":diff[0],"last":diff[-1],"first_values_control_test":[ctrl[diff[0]][a],inp[diff[0]][a]],"max_control_test":[max(v[a] for v in ctrl.values()),max(v[a] for v in inp.values())]})
    applied=any(inp[f][0x34]==30 and ctrl[f][0x34] in (2,3) and inp[f][0x7ef]==1 and ctrl[f][0x7ef]==0 for f in ctrl) if r["game"]=="salamander" else any(inp[f][0x45]==2 and ctrl[f][0x45]==0 and inp[f][0x46]==5 for f in ctrl)
    records=[]
    if index>=0 or life>=0 or applied:
        n="Sequência de dez comandos no controle" if index>=0 else "Bônus de 30 vidas"
        records.append({"id":rid+":hidden:controller","rom_id":rid,"name":n,"table_offset":index if index>=0 else None,"life_branch_offset":life if life>=0 else None,"sequence":["cima","cima","baixo","baixo","esquerda","direita","esquerda","direita","B","A"],"observed_reward":applied,"measurements":measures,"trial":rel(b/"Validation"/rid/"code-positive/proof.json"),"control":rel(b/"Validation"/rid/"code-control/proof.json"),"status":"teste diferencial confirmou o prêmio" if applied else "estrutura de ROM identificada, efeito não demonstrado pelo ensaio"})
    dump(b/"HiddenContent"/rid/"controller.json",records);print(rid,index,life,applied,flush=True)
if __name__=="__main__":
    with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(test,[r for r in corpus() if r["platform"]=="NES"]))
