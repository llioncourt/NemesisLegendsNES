"""Executa os dez desacordos do leitor musical numa placa diagnóstica com PPU e APU de NES."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import os
import struct
from common import ROOT, base, corpus, dump, file_sha, launch, read, rel, sha, write
from mesen_isolated import executable
from sound_oracle import events


def board(r, doc):
    """Preserva cada endereço lido pelo driver. Arranque e vetores existem somente nesta placa."""
    original=(ROOT/r["rom"]).read_bytes()
    offsets=doc["driver"]["source_offsets"]
    window=b"".join(original[p:p+8192] for p in offsets)
    nsfe=(ROOT/doc["nsfe_reader"]).read_bytes()
    parts={};i=4
    while i<len(nsfe):
        n,k=struct.unpack_from("<I4s",nsfe,i);i+=8;parts[k]=nsfe[i:i+n];i+=n
    assert parts[b"DATA"][:32768]==window
    unused=parts[b"BANK"].index(8)
    rom=bytearray(window)
    off=unused*4096;org=0x8000+off
    # SEI, CLD, no NMI or rendering. Stack and all pages of NES work RAM
    # start like the isolated CPU. Poll $2002 for the physical frame boundary.
    buf=bytearray.fromhex("78 d8 a2 fd 9a a9 00 8d 00 20 8d 01 20 a2 00")
    clear_pc=len(buf)
    for page in range(8):buf+=bytes([0x9d,0,page])
    buf+=bytes([0xe8,0xd0,(clear_pc-(len(buf)+3))&255])
    buf+=bytes.fromhex("2c 02 20 10 fb 2c 02 20 10 fb a9 0f 8d 15 40 a9 40 8d 17 40 a9")
    buf.append(doc["command"])
    def jsr(addr):return b"\x20"+struct.pack("<H",addr)
    init_call=org+len(buf)
    buf+=jsr(doc["driver"]["init_cpu"])
    play_call=org+len(buf)
    buf+=jsr(doc["driver"]["tick_cpu"])
    buf+=bytes.fromhex("2c 02 20 10 fb 4c")+struct.pack("<H",play_call)
    rom[off:off+len(buf)]=buf
    rom[-6:]=struct.pack("<HHH",org,org,org)
    changes={p for p in range(32768) if rom[p]!=window[p]}
    # Check the exact disk offsets fetched by the independent CPU, including
    # tables. The five titles here never fetch the diagnostic program.
    assert not {8+p//4096 for p in changes}.intersection(doc["possible_DMC_read_pages"])
    file_offsets={offsets[p//8192]+p%8192 for p in changes}
    assert all(not any(begin<=v<begin+length for v in file_offsets) for begin,length in doc["program_read_spans_file_offset_length"])
    head=bytearray(b"NES\x1a"+bytes([2,0,0,8])+bytes(8));head[11]=7
    head[12]=int(r["region"]=="Europe")
    return bytes(head)+bytes(rom), init_call, play_call


def run(job):
    r, source, prior=job
    doc=read(source);n=doc["ticks"];cmd=doc["command"]
    d=base(r)/"Validation"/r["id"]/f"sound-board-{cmd:02x}";d.mkdir(exist_ok=True,parents=True)
    image,init,play=board(r,doc)
    reader=d/"sonda.nes";write(reader,image)
    lua=(ROOT/"tools/sound_board.lua").read_text("utf8")
    sig=sha((sha(image)+lua+file_sha(ROOT/doc["native_trace"])+str(n)).encode())
    raw=d/"controle.apu.gz";flag=d/"ensaio.json"
    if flag.is_file() and raw.is_file() and read(flag)["signature"]==sig:return read(flag)
    scratch=ROOT/"cache/sound-board"/r["id"]/f"{cmd:02x}";scratch.mkdir(parents=True,exist_ok=True)
    stream=scratch/"trace.bin";script=scratch/"run.lua"
    write(script,f'local OUT=[[{stream.as_posix()}]]\nlocal INIT_CALL={init}\nlocal PLAY_CALL={play}\nlocal LIMIT={n}\n'+lua)
    with executable() as exe:
        launch([exe,"--testRunner","--enableStdout","--doNotSaveSettings","--timeout=300",script,reader],
               env=dict(os.environ,DOTNET_BUNDLE_EXTRACT_BASE_DIR=str(ROOT/"cache/dotnet")),timeout=320,log=ROOT/"logs"/f"placa-{r['id']}-{cmd:02x}.log")
    blob=stream.read_bytes();write(raw,gzip.compress(blob,mtime=0))
    a=events(gzip.decompress((ROOT/doc["native_trace"]).read_bytes()),n,False);b=events(blob,n,True)
    gaps=[i for i in range(n) if a[i]!=b[i]]
    result=dict(signature=sig,rom_id=r["id"],rom_sha256=r["sha256"],command=cmd,ticks=n,matching_ticks=n-len(gaps),exact=not gaps,
                writes=sum(map(len,b)),original_nsfe_gaps=n-prior["ticks_equal"],board_reader=rel(reader),reader_sha256=sha(image),
                physical_banks=doc["driver"]["source_offsets"],hardware_trace=rel(raw),native_trace=doc["native_trace"],
                first_different_ticks=[dict(tick=i,driver=a[i],board=b[i]) for i in gaps[:4]],
                scope="A CPU da placa diagnóstica inicia com RAM zerada, consulta o vblank da PPU e chama diretamente o driver uma vez por quadro. O rastro registra escritas apenas enquanto o código da ROM está sendo executado.")
    dump(flag,result);return result


def main():
    p=argparse.ArgumentParser();p.add_argument("--jobs",type=int,default=4);args=p.parse_args()
    selected=[];total=0;original_exact=0
    for r in corpus():
        if r["platform"]!="NES":continue
        for q in sorted((base(r)/"Validation"/r["id"]/"sound-driver").glob("cmd-*.json")):
            prior=read(q);total+=1;original_exact+=int(prior["exact"])
            if (r["game"]=="gradius2" and prior["command"] in (0x34,0x36)) or (r["game"]=="salamander" and prior["command"] in (0,0x40)):
                f=base(r)/"Audio/Original"/r["id"]/"comandos"/q.name
                selected.append((r,f,prior))
    with ThreadPoolExecutor(args.jobs) as ex:tests=list(ex.map(run,selected))
    overview={"commands":total,"original_reader_exact":original_exact,"retested":len(tests),"board_exact":sum(v["exact"] for v in tests),
              "matching_by_either_hardware_reader":original_exact+sum(v["exact"] and not old["exact"] for (_,_,old),v in zip(selected,tests)),
              "ticks":sum(v["ticks"] for v in tests),"matching_ticks":sum(v["matching_ticks"] for v in tests),
              "files":[rel(base(r)/"Validation"/r["id"]/f"sound-board-{t['command']:02x}/ensaio.json") for (r,_,_),t in zip(selected,tests)]}
    dump(ROOT/"Comparacao/placa-de-audio-nes.json",overview)
    print(overview["board_exact"],"/",len(tests),[(v["command"],v["matching_ticks"],v["ticks"]) for v in tests],flush=True)


if __name__=="__main__":
    main()

