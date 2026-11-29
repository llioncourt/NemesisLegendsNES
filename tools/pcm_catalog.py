"""Publica FLAC com metadados definidos pelo projeto e valida o PCM de cada comando."""
import argparse
import hashlib
from concurrent.futures import ThreadPoolExecutor
from common import ROOT,base,corpus,dump,launch,read,rel,sha,write

def u32(n):return n.to_bytes(4,"little")

def canonical(path,label):
    raw=path.read_bytes();assert raw.startswith(b"fLaC");p=4;info=None
    while p<len(raw):
        head=raw[p];n=int.from_bytes(raw[p+1:p+4],"big");chunk=raw[p+4:p+4+n]
        assert len(chunk)==n
        if head&127==0:
            assert p==4 and n==34;info=chunk
        p+=n+4
        if head&128:break
    assert info and p<len(raw) and raw[p]==255
    vendor=b"NemesisLegacy";field=("TITLE="+label).encode("utf8")
    comment=u32(len(vendor))+vendor+u32(1)+u32(len(field))+field
    result=b"fLaC\x00\x00\x00\x22"+info+b"\x84"+len(comment).to_bytes(3,"big")+comment+raw[p:]
    if result!=raw:write(path,result)
    return info

def run(row):
    rid=row["id"];b=base(row);records=[];binary=ROOT/"vendor/ffmpeg/ffmpeg.exe"
    for rec in read(b/"Audio/Original"/rid/"comandos/index.json"):
        f=ROOT/rec["audio"];cmd=rec["command"];info=canonical(f,row["name"]+f" / {cmd:02X}")
        bits=int.from_bytes(info[10:18],"big");samples=bits&0xfffffffff;depth=((bits>>36)&31)+1;channels=((bits>>41)&7)+1;rate=bits>>44
        assert depth==16 and channels==2
        pcm=launch([binary,"-hide_banner","-loglevel","error","-nostdin","-i",f,"-c:a","pcm_s16le","-f","s16le","-"],timeout=70)
        assert len(pcm)==samples*channels*2 and hashlib.md5(pcm).digest()==info[18:34],rec["id"]
        records.append(dict(id=rec["id"],command=cmd,file=rel(f),samples_per_channel=samples,Hz=rate,channels=channels,
                            PCM_bytes=len(pcm),PCM_sha256=sha(pcm),PCM_md5_FLAC=info[18:34].hex(),FLAC_sha256=sha(f.read_bytes())))
    dump(b/"Audio/Rendered"/rid/"PCM.json",records);print(rid,len(records),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--jobs",type=int,default=4);a=p.parse_args()
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:list(pool.map(run,[r for r in corpus() if r["platform"]=="NES"]))
