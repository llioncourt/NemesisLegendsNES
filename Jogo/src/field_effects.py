"""Read Gradius US destruction OAM and APU scripts directly from PRG/CHR."""
from collections import defaultdict
from itertools import permutations
import gzip
import struct

import numpy as np
from assets import BASE, RGB, cartridge, catalogue, packed_tile, tiles_nes
from hud import field_hud

FIRST_PAIR = 95
FRAME_TICKS = 5
SOUNDS = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 0xac, 0xf7, 0x3b)


def ink_mapping(source, palette):
    colors=RGB[np.frombuffer(source,dtype=np.uint8)].astype(int)
    choices=[]
    for group in range(4):
        for indices in permutations((1,2,3)):
            dest=RGB[np.array([palette[4*group+i] for i in indices])].astype(int)
            cost=int(((colors-dest)**2*[3,5,2]).sum())
            choices.append((cost,group,indices))
    _,group,indices=min(choices)
    return group,np.array([0,*indices])


def word(raw, offset):
    return struct.unpack_from("<H", raw, offset)[0]


def graphics(first_palette, sequel_palette, db):
    row, raw = cartridge("NES", "gradius")
    records = catalogue(row, "cnrom")
    cpu = lambda addr: addr - 0x8000 + 16
    if raw[cpu(0xae99):cpu(0xae99)+7] != bytes.fromhex("bd4c01d03ca905"):
        raise ValueError("Gradius explosion cadence")
    if raw[cpu(0xb983):cpu(0xb983)+7] != bytes.fromhex("a9ac2026cba904"):
        raise ValueError("Gradius boss destruction")
    paloff = next(a["source"]["palette_file"] for a in catalogue(row, "big-core") if a["category"] == "chefes")
    source_pal = raw[paloff+18:paloff+34]
    palettes=(first_palette,sequel_palette,first_palette[:8]+source_pal[:8])
    mappings=[[ink_mapping(source_pal[4*k+1:4*k+4],palette) for k in (0,1)] for palette in palettes]
    sequences, cells, trace = [], {}, {}
    blocks=[{} for _ in palettes]
    output = ""
    for script in (0, 1, 4, 2):
        address = word(raw, cpu(0xae71)+2*script)
        stop = raw.index(0, cpu(address), cpu(address)+16)
        sequence = list(raw[cpu(address):stop])
        sequences.append(sequence)
        for record in sequence:
            if record in cells:
                continue
            bank = 2 if script in (2, 4) else 0
            item = next(a for a in records if a["category"] == "metasprites" and a["details"]["record"] == record and bank in a["details"]["banks"])
            src = item["source"]
            parts = item["details"]["parts_y_tile_attr_x"]
            pos = src["file_offset"]
            data = raw[pos:pos+1+4*len(parts)]
            if data != bytes([len(parts)] + [n & 255 for p in parts for n in p]):
                raise ValueError(("Metasprite record", hex(record)))
            poses=[[] for _ in palettes]
            for (y, tile, attr, x), location in zip(parts, src["chr_tile_offsets_by_bank"][str(bank)]):
                pattern = raw[location:location+32]
                center=16 if script in (2,4) else 8
                for style,style_map in enumerate(mappings):
                    group,lut=style_map[attr&3]
                    mapped=lut[tiles_nes(pattern)]
                    ink=b"".join(packed_tile(t) for t in mapped)
                    idx=blocks[style].setdefault(ink,len(blocks[style]))+FIRST_PAIR
                    tile_id=2*idx+int(idx>=96)  # in 8x16 mode, bit 0 selects the pattern table
                    poses[style].append((y-center,tile_id,attr&252 | group,x-center))
            cells[record]=poses
            trace[str(record)] = {"file_offset":pos,"chr_bank":bank,"pairs":src["chr_tile_offsets_by_bank"][str(bank)]}
    if any(FIRST_PAIR+len(b)>128 for b in blocks):
        raise ValueError("Explosion CHR window")
    sequence_bytes=[]
    for seq in sequences:
        sequence_bytes.extend(seq+[0]*(6-len(seq)))
    output+=db("blast_frames", [list(cells).index(v) if v else 255 for v in sequence_bytes])
    output+=db("blast_lengths", [len(s)*FRAME_TICKS for s in sequences])
    for k,sequence in enumerate(sequences):
        output+=f"BLAST_LENGTH_{k} = {len(sequence)*FRAME_TICKS}\n"
    names=[f"blast_pose_{style}_{k:02x}" for style in range(len(palettes)) for k in cells]
    for prefix in ("<",">"):
        output+="blast_"+("lo" if prefix=="<" else "hi")+":\n db "+",".join(prefix+n for n in names)+"\n"
    poses=[variants[style] for style in range(len(palettes)) for variants in cells.values()]
    for name,parts in zip(names,poses):
        output+=db(name,[len(parts)]+[v&255 for part in parts for v in part])
    output+=f"BLAST_POSES = {len(cells)}\n"
    output+=db("arena_obj_inks",source_pal[:8])
    return [b"".join(b) for b in blocks],output,{"rom":row["sha256"],"ticks_per_frame":FRAME_TICKS,"scripts":sequences,
            "records":trace,"chr_pairs":len(blocks[0]),"boss_obj_palettes":list(source_pal[:8])}



def install_ink(table, ink):
    start=FIRST_PAIR*32
    if len(table)!=4096 or any(table[start:]) or len(ink)!=1056:
        raise ValueError("Field patterns overlap the HUD or burst pair")
    return table[:start]+ink[:32]+field_hud()[0]


def decode_lane(raw, start, off, cyclic):
    base = 16-0x8000
    pc = base+start
    tick = duration = detune = sweep = shadow = last3 = counter = 0
    ret = None
    silence = 0 if off == 8 else 0x30
    groups = defaultdict(list)
    groups[0].extend([(0,silence),(1,silence)])
    while tick < 512:
        op = raw[pc]
        if op == 0xff:
            if ret is not None:
                pc, ret = ret, None
                continue
            groups[tick].append((0,silence))
            return groups, tick
        if op == 0xfd:
            ret, pc = pc+3, base+word(raw,pc+1)
            continue
        if op == 0xfe:
            n = raw[pc+1]
            if cyclic and word(raw,pc+2)==start:
                return groups,tick
            counter=(counter+1)&255
            if counter==n:
                pc+=4
                counter=0
            else:
                pc=base+word(raw,pc+2)
            continue
        while True:
            if raw[pc]&0xf0==0x20:
                duration,shadow=raw[pc]&15,raw[pc+1]
                groups[tick].append((0,shadow))
                pc+=2
            if off==8:
                break
            if raw[pc]==0x11:
                detune=raw[pc+1]
                pc+=2
                continue
            if raw[pc]==0x10:
                sweep=raw[pc+1]
                groups[tick].append((1,sweep))
                pc+=2
            if shadow&16:
                pc+=int(raw[pc]==0xf8)
                shadow=shadow&0xf0 | raw[pc]>>4
                groups[tick].append((0,shadow))
            break
        period=(raw[pc]&7)*256+raw[pc+1]
        if off<8 and period:
            period+=detune
        high=8|(period>>8)
        if off==8 or high!=last3 or not shadow&16 or sweep:
            groups[tick].append((3,high))
            last3=high
        groups[tick].append((2,period&255))
        pc+=2
        tick+=duration or 256
    raise ValueError(("Unterminated Gradius effect",hex(start)))


def sounds(db):
    cart,raw=cartridge("NES","gradius")
    if raw[16+0x9afa-0x8000:16+0x9aff-0x8000] != bytes.fromhex("a93b4c1eec"):
        raise ValueError("Gradius USA Start-to-pause sound command")
    names=[];report={};lanes={};out="";formats={}
    # One format index replaces the repeated register-number sequence per tick.
    for index,cmd in enumerate(SOUNDS,1):
        pos=0xefcd-0x8000+16+3*(cmd&63)
        fixture=BASE/"BaseNES/Audio/Original"/cart["id"]/"comandos"/f"cmd-{cmd:02x}.apu.gz"
        evidence=list(struct.iter_unpack("<IHB",gzip.decompress(fixture.read_bytes())))
        row=["0"]*4
        log=[]
        for n in range(1+(cmd>>6)):
            off=raw[pos+3*n]
            start=word(raw,pos+3*n+1)
            events,end=decode_lane(raw,start,off,cmd==15)
            expected=[(t,a-0x4000-off,v) for t,a,v in evidence if 0x4000+off<=a<0x4004+off and (cmd!=15 or t<end)]
            got=[(t,a,v) for t,batch in events.items() for a,v in batch]
            if got!=expected:
                raise ValueError(("APU trace",hex(cmd),off,next(((u,v) for u,v in zip(got,expected) if u!=v),(len(got),len(expected)))))
            data=[]
            times=list(events)
            for j,t in enumerate(times):
                batch=events[t]
                fmt=tuple(reg for reg,_ in batch)
                key=formats.setdefault(fmt,len(formats))
                delay=times[j+1]-t if j+1<len(times) else max(1,end-t)
                data.extend((delay,key,*[v for _,v in batch]))
            data.append(0)
            label=lanes.setdefault(bytes(data),f"sfx_{cmd:02x}_{off//4}")
            row[off//4]=label
            log.append({"lane":off//4,"cpu":start,"last_tick":end,"writes_checked":len(got)})
        report[f"{cmd:02X}"]=log
        names.extend(row)
        out+=f"SND_{cmd:02X} = {index-1}\n"
    for name,op in (("fx_sound_lo","<"),("fx_sound_hi",">")):
        out+=name+":\n db "+",".join(op+k if k!="0" else "0" for k in names)+"\n"
    for data,label in lanes.items():
        out+=db(label,data)
    for op,suffix in (("<","lo"),(">","hi")):
        out+="fx_format_"+suffix+":\n db "+",".join(op+"fx_fmt_"+str(i) for i in formats.values())+"\n"
    for fmt,idx in formats.items():
        out+=db("fx_fmt_"+str(idx),[*fmt,255])
    out+="SOUND_COUNT = "+str(len(SOUNDS))+"\n"
    return out,report
