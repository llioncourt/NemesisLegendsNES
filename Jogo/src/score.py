"""Compile the MSX stage conductor and each voice's independent note loop."""
import hashlib
import json
import struct
from assets import BASE, cartridge, catalogue


def timeline(channel):
    total=channel["ticks"]
    note_at=bytearray([255])*total
    for start,end,pitch in channel["notes"]:
        note_at[start:end]=bytes([pitch])*(end-start)
    bounds={0,total}
    bounds.update(t for a,b,p in channel["notes"] for t in (a,b))
    loop=channel.get("loop_ticks")
    if loop:
        bounds.update(loop)
    events=bytearray()
    split={}
    ordered=sorted(bounds)
    for start,end in zip(ordered,ordered[1:]):
        split[start]=len(events)
        for pos in range(start,end,255):
            events.extend((min(255,end-pos),note_at[pos]))
    return events,split[loop[0]] if loop and loop[0]<loop[1] else None


def nes_voices():
    row,_=cartridge("NES","gradius")
    index={}
    for a in catalogue(row,"audio"):
        if a["category"]!="partituras":continue
        path=BASE/a["file"]
        blob=path.read_bytes()
        if hashlib.sha256(blob).hexdigest()!=a["sha256"]:raise ValueError(path)
        for voice in json.loads(blob)["channels"]:
            key=voice_shape(voice)
            if key is not None:index.setdefault(key,[]).append((a["id"],voice))
    return index


def voice_shape(voice):
    notes=voice.get("notes",[])
    if len(notes)<8 or len({p for _,_,p in notes})<3:return None
    base=notes[0][2]
    return (voice["ticks"],tuple(voice.get("loop_ticks") or ()),tuple((a,b,p-base) for a,b,p in notes))


def assemble_score(rooms, data, db):
    row,raw=cartridge("MSX","gradius")
    items={int(a["id"].rsplit("-",1)[1],16):a for a in catalogue(row,"audio") if a["category"]=="partituras"}
    cues=[]
    ids=[]
    for r in rooms:
        ptr=struct.unpack_from("<H",raw,0x3056+2*r["slot"])[0]-0x4000
        stage=[]
        while True:
            column,request=struct.unpack_from("<HB",raw,ptr);ptr+=3
            key=request if request==255 else request&127
            if key not in ids:ids.append(key)
            stage.append((column,ids.index(key)))
            if column==65535:break
        cues.append(stage)
    ending_ids=(0x41,0x38,0x3b,0x44,0x29)
    for key in ending_ids:
        if key not in ids:ids.append(key)
    music_ids=[key for key in ids if key!=255]
    effects=list(range(1,0x16))
    ids.extend(key for key in effects if key not in ids)
    native=nes_voices()
    reused=[]
    tracks=[]
    for key in ids:
        channels=[]
        if key!=255:
            a=items[key]
            path=BASE/a["file"]
            if hashlib.sha256(path.read_bytes()).hexdigest()!=a["sha256"]:raise ValueError(path)
            channels=json.loads(path.read_bytes())["channels"]
            for lane,voice in enumerate(channels):
                candidates=native.get(voice_shape(voice),[])
                if candidates:
                    name,other=min(candidates,key=lambda pair:(abs(pair[1]["notes"][0][2]-voice["notes"][0][2]),pair[0]))
                    # Maintain the common key across mixed MSX and NES voices.
                    shift=voice["notes"][0][2]-other["notes"][0][2]
                    channels[lane]={**other,"notes":[[a,b,p+shift] for a,b,p in other["notes"]]}
                    reused.append({"msx_request":key,"msx_voice":lane,"nes_reference":name,"nes_channel":other.get("channel"),"transpose":shift})
        voices=[timeline(c) for c in channels]
        while len(voices)<3:voices.append((b"",None))
        length=6+sum(len(seq)+3 for seq,loop in voices)
        bank,addr=data.add(bytes(length))
        header=bytearray();body=bytearray()
        for seq,loop in voices:
            start=addr+6+len(body)
            header.extend(struct.pack("<H",start))
            body.extend(seq)
            body.extend(struct.pack("<BH",0,0 if loop is None else start+loop))
        pos=addr-0xc000
        data.write(bank,0xc000+pos,header+body)
        tracks.append((bank,addr))
    data_inc=f"FORGE_BGM_COUNT = {len(music_ids)}\nFORGE_SFX_COUNT = {len(effects)}\n"
    data_inc+=db("preview_apu_id",[ids.index(key) for key in music_ids+effects])
    offsets=[]
    all_cues=[]
    for stage in cues:
        offsets.append(len(all_cues))
        all_cues.extend(stage)
    for name,values in (
            ("cue_offset",offsets),("cue_lo",[col&255 for col,i in all_cues]),
            ("cue_hi",[col>>8 for col,i in all_cues]),("cue_track",[i for col,i in all_cues]),
            ("track_bank",[b for b,a in tracks]),("track_lo",[a&255 for b,a in tracks]),
            ("track_hi",[a>>8 for b,a in tracks])):
        data_inc+=db(name,values)
    def periods(divider,count):
        return [min(2047,max(8,round(1789773/(divider*440*2**((n-69)/12)))-1)) for n in range(count)]
    # The triangle steps at half the pulse rate: its period for note n is the
    # pulse period of note n+12. One pulse table of 140 notes serves both.
    pulse=periods(16,140)
    if periods(32,128)!=pulse[12:]:raise ValueError("Triangle periods are not the pulse table an octave up")
    data_inc+=db("pulse_lo",[t&255 for t in pulse])+db("pulse_hi",[t>>8 for t in pulse])
    data_inc+="triangle_lo = pulse_lo+12\ntriangle_hi = pulse_hi+12\n"
    data_inc+=db("ending_track",[ids.index(k) for k in ending_ids])
    return data_inc,reused,ids, music_ids
