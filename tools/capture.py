"""Captura de vídeo, registradores, memória e uso do PRG em dois emuladores."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from common import ROOT, base, corpus, dump, file_sha, launch, rel, sha, write

def record(job):
    row,frames,label,*slots=job
    run=base(row)/"Validation"/row["id"]/label
    run.mkdir(parents=True,exist_ok=True)
    script=ROOT/"tools"/("nes_trace.lua" if row["platform"]=="NES" else "msx_trace.tcl")
    isolation=(ROOT/"tools/mesen_isolated.py").read_bytes() if row["platform"]=="NES" else b""
    version=sha(script.read_bytes()+isolation+str((frames,slots)).encode()+row["sha256"].encode())
    check=run/"complete.json"
    from common import read
    if check.exists() and read(check).get("signature")==version and (run/"frames.txt").exists():
        return row["id"]+" retomado"
    env=dict(os.environ)
    path=run.as_posix()
    if row["platform"]=="NES":
        conf=ROOT/"vendor/mesen/settings.json"
        lua=run/"session.lua"
        settings=""
        if slots:
            registers,guard,value={"gradius":("{0x19}","nil",0),"gradius2":("{0x50,0x63}","0x4f8",1),"salamander":("{0x30}","0x84",90)}[row["game"]]
            settings=f"local STAGE_SLOT={slots[0]}\nlocal STAGE_RAM={registers}\nlocal GUARD_RAM={guard}\nlocal GUARD_VALUE={value}\n"
        write(lua,f'local OUT=[[{path}]]\nlocal FRAMES={frames}\n'+settings+script.read_text(encoding="utf-8"))
        args=[ROOT/"vendor/mesen/Mesen.exe","--testRunner","--enableStdout","--doNotSaveSettings","--timeout=120",lua,ROOT/row["rom"]]
        native=ROOT/"cache"/"dotnet";native.mkdir(exist_ok=True)
        env["DOTNET_BUNDLE_EXTRACT_BASE_DIR"]=str(native)
    else:
        tool=ROOT/"vendor/openmsx"
        local=run/"userdata";local.mkdir(exist_ok=True)
        env.update(OPENMSX_USER_DATA=str(local),OPENMSX_SYSTEM_DATA=str(tool/"share"),SDL_AUDIODRIVER="dummy")
        tcl=run/"session.tcl"
        write(tcl,"set out {"+path+"}\nset frames "+str(frames)+"\n"+script.read_text(encoding="utf-8"))
        args=[tool/"openmsx.exe","-machine","C-BIOS_MSX1_JP","-cart",ROOT/row["rom"],"-romtype",row["mapper"],"-script",tcl]
    log=ROOT/"logs"/(row["id"]+"-"+label+".log")
    if row["platform"]=="NES":
        from mesen_isolated import executable
        if (run/"prg.cdl").exists() and not (run/"prg.shared-cache.cdl").exists():
            write(run/"prg.shared-cache.cdl",(run/"prg.cdl").read_bytes())
        with executable() as binary:
            launch([binary,*args[1:]],env=env,timeout=145,log=log)
    else:
        launch(args,env=env,timeout=145,log=log)
    if not (run/"frames.txt").exists() or int((run/"frames.txt").read_text())!=frames:
        e=run/"error.txt"
        raise RuntimeError((e.read_text() if e.exists() else "Execução sem marcador final")+" "+row["id"])
    dump(check,{"rom_id":row["id"],"rom_sha256":row["sha256"],"signature":version,"frames":frames,
                "emulator":"Mesen 2.1.1" if row["platform"]=="NES" else "openMSX 22.0",
                "stimulus":rel(run/("session.lua" if row["platform"]=="NES" else "session.tcl")),"scenario":label,"requested_stage_slot":slots[0] if slots else None})
    return row["id"]+" "+str(frames)

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--frames",type=int,default=1800)
    ap.add_argument("--jobs",type=int,default=3);ap.add_argument("--select",default="");ap.add_argument("--label",default="partida")
    ap.add_argument("--stages",action="store_true");args=ap.parse_args()
    dump(ROOT/"vendor/mesen/settings.json",{"Debug":{"ScriptWindow":{"AllowIoOsAccess":True,"ScriptTimeout":20}},"Nes":{"RamPowerOnState":"AllZeros"}})
    tasks=[(r,args.frames,args.label) for r in corpus() if args.select.casefold() in r["id"]]
    if args.stages:
        tasks=[(r,args.frames,f"stage-{n:02d}",n) for r,_,_ in tasks if r["platform"]=="NES" for n in range(6 if r["game"]=="salamander" else 7)]
    failed=[]
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        pending=[(r[0]["id"],pool.submit(record,r)) for r in tasks]
        for rid,future in pending:
            try: print(future.result(),flush=True)
            except Exception as err: failed.append(rid);print(rid,str(err),flush=True)
    return int(bool(failed))
if __name__=="__main__":
    raise SystemExit(main())
