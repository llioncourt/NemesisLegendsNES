"""Decode the sound data of the 1989 SCC+ edition of Nemesis, directly from disk sectors."""
from dataclasses import dataclass, replace
from functools import lru_cache
from hashlib import sha1, sha256
from math import log2
from pathlib import Path
import struct

SOURCE = Path(__file__).resolve().parents[1]/"referencia/Audio/Konami Game Collection Vol 3.rom"
DIGEST = "b9a41c8b9dee0b6c4cf515597331c51018a27e52992f4e61b741b1c3acd6580a"
BASE = 0x4000
DRUM_TABLES = {4:(0x5081,0x5168),8:(0x5254,0x5368),16:(0x547c,0x547c)}
LENGTHS = (2,4,3,2,1,2,2,3,1,2,2,1,1,2,2,1,1,1,1,2,2,3,1,4,4,3,2)


def sector(blob, index):
    bank, address, size = struct.unpack_from("<BHH",blob,0x4000+5*index)
    start = bank*8192+(address&8191)
    data = blob[start:start+size]
    if size == 512:
        return data
    it = iter(data)
    left = bits = 0
    def bit():
        nonlocal left,bits
        if not left:
            bits = next(it)
            left = 8
        left -= 1
        return (bits >> left)&1
    out = bytearray([next(it)])
    while len(out)<512:
        if not bit():
            out.append(next(it))
            continue
        run = 1
        while bit():
            run = run*2+bit()
        distance = next(it)
        if distance&128:
            distance = (distance&127)+128+(bit()<<8)+(bit()<<7)
        distance += 1
        if distance>len(out) or len(out)+run+1>512:
            raise ValueError(("Invalid DSK2ROM sector",index))
        for _ in range(run+1):
            out.append(out[-distance])
    return bytes(out)


@lru_cache(maxsize=1)
def sound_memory():
    rom = SOURCE.read_bytes()
    if sha256(rom).hexdigest()!=DIGEST:
        raise ValueError("Music-only KGC source hash")
    count = struct.unpack_from("<H",sector(rom,0),19)[0]
    disk = b"".join(sector(rom,i) for i in range(count))
    if sha1(disk).hexdigest()!="82c6c7131339362caea918649ce5b1f0a2cddb43":
        raise ValueError("Music-only disk sector map")
    return disk[0x4a000:0x52000]


def byte(address):
    if not BASE<=address<0xc000:
        raise ValueError(("SCC+ address",hex(address)))
    return sound_memory()[address-BASE]


def word(address):
    return byte(address) | byte(address+1)<<8


def wave_data(index):
    address = word(0x558f+2*index)
    return bytes(byte(address+n) for n in range(32))


@dataclass(frozen=True)
class Tone:
    period:int=0
    level:int=0
    wave:int=0
    noise:int=-1
    tone:bool=True
    envelope:tuple=()
    minimum:int=0
    attack:int=0
    vibrato:tuple=()
    wave_cycle:int=0
    def midi(self):
        if not self.tone or not self.period or not self.level:
            return 255
        return max(0,min(127,round(69+12*log2(1789772.5/(16*self.period*440)))))


SILENT = Tone()


@lru_cache(None)
def percussion(mode,bank,key):
    directory=DRUM_TABLES[mode][int(bank==1)]
    if key>= (10 if mode==4 else 12):
        return ()
    pc=word(directory+2*key)
    fmt=duration=1
    period=level=noise=0
    steps=[]
    while byte(pc)!=255:
        op=byte(pc)
        pc+=1
        if 0xe0<=op<=0xe3:
            fmt=op&3
            if fmt:
                duration=byte(pc) or 256
                pc+=1
        elif op==0xe4:
            noise=byte(pc)&31
            pc+=1
        elif op in (0xe5,0xe6,0xe7,0xe8):
            pc+=LENGTHS[op-0xe4]-1
        elif op>=0xd0:
            raise ValueError(("Percussion command",hex(pc-1),hex(op)))
        else:
            if fmt>=2:
                period=((op&15)<<8)|byte(pc)
                pc+=1
                level=(op>>4)+2
            else:
                level=(op&15)+2 if fmt else 0
            steps.append((duration,Tone(period,min(15,level),noise=noise if fmt in (1,3) else -1,tone=fmt>=2)))
        if len(steps)>128:
            raise ValueError(("Drum without an end",hex(pc)))
    return tuple(steps)


@dataclass
class Lane:
    address:int
    events:list
    loop:int|None
    ticks:int


def decode_lane(start):
    pc=start
    mode=fmt=octave=gate=flags=detune=cycle=0
    length=unit=1
    ret=0
    counters=[0,0]
    note=Tone()
    env=()
    vib=(0,0,0)
    env_min=env_attack=0
    seen={}
    events=[]
    tick=0
    while True:
        state=(pc,mode,fmt,octave,gate,flags,detune,cycle,length,unit,ret,tuple(counters),note.wave,note.level,env,vib,env_min,env_attack)
        if state in seen:
            loop=seen[state]
            if loop==tick:
                raise ValueError(("Empty score loop",hex(pc)))
            return Lane(start,events,loop,tick)
        seen[state]=tick
        a=pc
        op=byte(pc)
        pc+=1
        if op==255:
            return Lane(start,events,None,tick)
        if len(seen)>90000:
            raise ValueError(("Runaway score",hex(start)))
        if op>=0xd0:
            q=byte(pc)
            if op<=0xd5: octave=op&15
            elif op in (0xd6,0xd7): pc+=2
            elif op==0xdb: env_min=q;pc+=1
            elif op==0xdc: env_min=0
            elif op==0xdd: env=(op,q,byte(pc+1));pc+=2
            elif op<=0xdf: pass
            elif op<=0xe3:
                fmt=op&3
                flags&=~64
                if fmt: length=q or 256;pc+=1
            else:
                pc+=LENGTHS[op-0xe4]-1
                if op==0xe9: unit=q
                elif op==0xea: note=replace(note,level=q&15);env_attack=q>>4
                elif op==0xeb: env=(op,q,byte(a+2))
                elif op==0xec: env=()
                elif op==0xed: gate=q&15
                elif op==0xee: detune=q
                elif op==0xef: detune=0
                elif op==0xf0: vib=(0,0,0)
                elif op==0xf1: vib=(q>>4,q&15,vib[2])
                elif op==0xf2: vib=(*vib[:2],q)
                elif op==0xf3: vib=(*vib[:2],0)
                elif op==0xf4: flags|=64
                elif op==0xf5: flags|=32
                elif op==0xf6: flags&=~96
                elif op==0xf8:
                    note=replace(note,wave=q&127)
                    cycle=0
                    if q&128: cycle=byte(pc);pc+=1
                elif op==0xf9: ret=pc;pc=word(a+1)
                elif op==0xfa:
                    if not ret: raise ValueError(("Return without call",hex(a)))
                    pc=ret
                elif op in (0xfb,0xfc):
                    j=op-0xfb
                    counters[j]=(counters[j]+1)&255
                    if counters[j]!=q: pc=word(a+2)
                    else: counters[j]=0
                elif op==0xfd: pc=word(a+1)
                elif op==0xfe: mode=q
            continue
        key=op>>4
        if mode&1 or mode&28:
            duration=(unit*((op&15)+1))&255 or 256
        else:
            duration=length
        if mode&1:
            tone=replace(note,period=(byte(0x423e+key)<<octave)+detune,tone=key<12,
                         envelope=env,minimum=env_min,attack=gate,vibrato=vib,wave_cycle=cycle)
            events.append((tick,duration,tone))
        elif mode&28:
            used=0
            for n,tone in percussion(mode&28,octave,key):
                n=min(n,duration-used)
                if n<=0: break
                events.append((tick+used,n,tone))
                used+=n
            if used<duration:events.append((tick+used,duration-used,SILENT))
        elif mode&2:
            if fmt>=2:
                if not flags&96:
                    per=((op&15)<<8)|byte(pc);pc+=1
                    note=replace(note,period=per,level=min(15,(op>>4)+2))
                elif flags&64:note=replace(note,period=(note.period&0xf00)|op)
                else:note=replace(note,period=((op&15)<<8)|(note.period&255),level=min(15,(op>>4)+2))
            elif fmt==1:note=replace(note,level=min(15,(op&15)+2))
            else: note=replace(note,level=0)
            events.append((tick,duration,note))
        else:
            raise ValueError(("Invalid score mode",mode,hex(a)))
        tick+=duration


@lru_cache(None)
def song(request):
    head=word(0x4e01+2*request)
    if head==0x506b:
        return {}
    mask=byte(head)
    channels=[i for i in range(8) if mask & (128>>i)]
    return {lane:decode_lane(word(head+2+i*2)) for i,lane in enumerate(channels)}
