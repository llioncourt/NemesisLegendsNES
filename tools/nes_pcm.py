"""PCM de execução independente das ROMs NES pelo núcleo Nestopia da API libretro."""
import ctypes as c
import os
import sys
import wave
from common import *

class Game(c.Structure):
    _fields_=[("path",c.c_char_p),("data",c.c_void_p),("size",c.c_size_t),("meta",c.c_char_p)]
class Geometry(c.Structure):
    _fields_=[("width",c.c_uint),("height",c.c_uint),("max_width",c.c_uint),("max_height",c.c_uint),("aspect",c.c_float)]
class AV(c.Structure):
    _fields_=[("geometry",Geometry),("fps",c.c_double),("sample_rate",c.c_double)]
class Variable(c.Structure):
    _fields_=[("key",c.c_char_p),("value",c.c_char_p)]
def record(r):
    dll=c.CDLL(str(ROOT/"vendor/nestopia/nestopia_libretro.dll"))
    callbacks=[]
    buffers=[]
    frame=0; samples=0
    folder=base(r)/"Audio/Rendered"/r["id"];folder.mkdir(parents=True,exist_ok=True)
    path=folder/"partida-nestopia.wav"
    def bind(name,result,params,fn):
        typ=c.CFUNCTYPE(result,*params);callback=typ(fn);callbacks.append(callback)
        fun=getattr(dll,"retro_set_"+name);fun.argtypes=[typ];fun(callback)
    directory=c.c_char_p(os.fsencode(ROOT/"vendor/nestopia"))
    values={};pixel=[None]
    def env(cmd,data):
        if cmd in (9,30,31):
            c.cast(data,c.POINTER(c.c_char_p))[0]=directory;return True
        if cmd==10:
            pixel[0]=c.cast(data,c.POINTER(c.c_int))[0];return True
        if cmd==16:
            arr=c.cast(data,c.POINTER(Variable));i=0
            while arr[i].key:
                values[arr[i].key]=arr[i].value.split(b";",1)[-1].strip().split(b"|")[0];i+=1
            return True
        if cmd==15:
            v=c.cast(data,c.POINTER(Variable)).contents
            if v.key not in values:return False
            v.value=values[v.key];return True
        if cmd==17:
            c.cast(data,c.POINTER(c.c_bool))[0]=False;return True
        return False
    bind("environment",c.c_bool,[c.c_uint,c.c_void_p],env)
    bind("video_refresh",None,[c.c_void_p,c.c_uint,c.c_uint,c.c_size_t],lambda *args:None)
    def batch(ptr,count):
        buffers.append(c.string_at(ptr,count*4));return count
    bind("audio_sample_batch",c.c_size_t,[c.POINTER(c.c_int16),c.c_size_t],batch)
    import struct
    bind("audio_sample",None,[c.c_int16,c.c_int16],lambda l,r:buffers.append(struct.pack("<hh",l,r)))
    bind("input_poll",None,[],lambda:None)
    def input_state(port,dev,index,key):
        if port:return 0
        return int(key==3 and frame in (145,320) or (frame>330 and (key==8 and frame%6<3 or key==0 and frame%8<4)))
    bind("input_state",c.c_int16,[c.c_uint]*4,input_state)
    dll.retro_init()
    rom=ROOT/r["rom"];raw=rom.read_bytes();buf=c.create_string_buffer(raw);info=Game(os.fsencode(rom),c.cast(buf,c.c_void_p),len(raw),None)
    dll.retro_load_game.argtypes=[c.POINTER(Game)];dll.retro_load_game.restype=c.c_bool
    if not dll.retro_load_game(c.byref(info)):raise RuntimeError("Nestopia recusou "+r["id"])
    av=AV();dll.retro_get_system_av_info(c.byref(av))
    with wave.open(str(path),"wb") as w:
        w.setparams((2,2,round(av.sample_rate),0,"NONE",""))
        for frame in range(3600):
            dll.retro_run()
            pcm=b"".join(buffers);buffers.clear();w.writeframesraw(pcm);samples+=len(pcm)//4
    dll.retro_unload_game();dll.retro_deinit()
    assert samples>0
    dump(folder/"partida-nestopia.json",{"rom_id":r["id"],"sha256_rom":r["sha256"],"emulator":read(ROOT/"config/native.lock.json")[1],"frames":3600,"fps":av.fps,"sample_rate":av.sample_rate,"stereo_frames":samples,"sha256_pcm_file":file_sha(path),"method":"libretro audio callback, jogo completo emulado com roteiro de entrada"})
if __name__=="__main__":
    if len(sys.argv)>1:record(next(x for x in corpus() if x["id"]==sys.argv[1]))
    else:
        from concurrent.futures import ThreadPoolExecutor
        def task(r):
            launch([PY,"-X","utf8",__file__,r["id"]],timeout=150,log=ROOT/"logs"/("pcm-"+r["id"]+".log"));return r["id"]
        with ThreadPoolExecutor(max_workers=3) as ex:
            for result in ex.map(task,[r for r in corpus() if r["platform"]=="NES"]):print(result,flush=True)
