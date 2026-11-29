"""WAV do misturador do openMSX e comparação do PSG durante o mesmo roteiro de partida."""
import wave
import os
from concurrent.futures import ThreadPoolExecutor
from common import *
def run(r):
    b=base(r);rid=r["id"];folder=b/"Audio/Rendered"/rid;folder.mkdir(parents=True,exist_ok=True)
    d=b/"Validation"/rid/"mixer";d.mkdir(parents=True,exist_ok=True);path=folder/"partida-openmsx.wav"
    template=(ROOT/"tools/msx_trace.tcl").read_text(encoding="utf8")
    template=template.replace("proc tick {} {","record start {"+path.as_posix()+"} -audioonly\nproc tick {} {").replace("close $audio","record stop\n        close $audio")
    script=d/"session.tcl";write(script,"set out {"+d.as_posix()+"}\nset frames 3600\n"+template)
    core=ROOT/"vendor/openmsx";env=dict(os.environ,OPENMSX_USER_DATA=str(d/"userdata"),OPENMSX_SYSTEM_DATA=str(core/"share"),SDL_AUDIODRIVER="dummy")
    launch([core/"openmsx.exe","-machine","C-BIOS_MSX1_JP","-cart",ROOT/r["rom"],"-romtype",r["mapper"],"-script",script],env=env,timeout=220,log=ROOT/"logs"/(rid+"-mixer.log"))
    assert (d/"frames.txt").is_file() and path.is_file(),list(folder.glob("*partida*"))
    with wave.open(str(path)) as f:
        size=f.getnframes();hz=f.getframerate();channels=f.getnchannels();assert size>hz*45
    aa=file_sha(d/"psg.bin");aa0=file_sha(b/"Validation"/rid/"partida/psg.bin")
    dump(folder/"partida-openmsx.json",{"rom_id":rid,"frames":3600,"source":rel(script),"audio":rel(path),"samples_per_channel":size,"channels":channels,"sample_rate":hz,"sha256":file_sha(path),"psg_replay_equal":aa==aa0,"register_sha256":aa,"baseline_register_sha256":aa0})
    print(rid,size,aa==aa0,flush=True)
if __name__=="__main__":
    with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(run,[r for r in corpus() if r["platform"]=="MSX"]))
