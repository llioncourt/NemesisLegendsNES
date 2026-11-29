"""The Gradius NES articulated arm, using the first MSX game's spawn schedule."""
import json
from hashlib import sha256
import struct

import numpy as np
from assets import BASE, RGB, cartridge, catalogue, packed_tile, tiles_nes


def arms(table, palette):
    cart, raw = cartridge("NES", "gradius")
    records = catalogue(cart, "bracos-fase-5")
    by_name = {a["id"].rsplit("/", 1)[1]: a for a in records}
    native = by_name["tentaculos-fase-5"]
    path = BASE / native["file"]
    if sha256(path.read_bytes()).hexdigest() != native["sha256"]:
        raise ValueError(path)
    schedule = json.loads(path.read_bytes())
    src = native["source"]
    patterns = tiles_nes(raw[src["chr_file"]:src["chr_file"] + 8192])
    off = src["palette"]["file_offset"] + 2
    old = np.frombuffer(raw[off:off + 16], np.uint8).reshape(4, 4)
    installed = np.frombuffer(palette, np.uint8).reshape(4, 4)
    rgb = RGB.astype(np.int32)
    pairs = {table[i:i+32]: i//32 for i in range(0, len(table), 32)}
    poses = []
    origins = []
    names = ([f"braco-cabeca-{i:02x}" for i in range(16)] + ["braco-elo-0", "braco-elo-1"]
             + [f"braco-nucleo-{i:02x}" for i in range(0x81, 0x85)] + ["tiro-do-tentaculo"])
    # The catalogue supplies addresses. Recover each OAM record again from PRG,
    # including the heads and links emitted as immediate operands by the engine.
    cnrom={a['id']:a for a in catalogue(cart,'cnrom')}
    prg=raw[cart['prg_start']:cart['prg_start']+cart['prg_size']]
    link_signature=bytes.fromhex('a9 f7 a4 aa d0')
    if prg.count(link_signature)!=1:raise ValueError('Articulated link routine')
    link=cart['prg_start']+prg.index(link_signature)
    if raw[link+35]!=0xc0:raise ValueError('Vulnerable joint selector')
    weak=raw[src['head_selector']['file_offset']+1]-raw[link+36]
    if weak!=schedule['vulnerable_segment_index']:raise ValueError('Joint index')
    for i,name in enumerate(names):
        record = by_name[name]
        if i<16:
            attr=raw[src['head_attributes']['file_offset']+i//4]
            parts=[(-8 if attr&128 else 0,raw[src['head_tiles']['file_offset']+i],attr,0)]
        elif i<18:
            parts=[(0,raw[link+1],raw[link+(34 if i==16 else 40)],0)]
        else:
            origin=cnrom[record['source']['record']]['source']
            ptr=struct.unpack_from('<H',raw,origin['table_offset'])[0]
            at=cart['prg_start']+ptr-0x8000
            if at!=origin['file_offset']:raise ValueError('Core or shot pointer')
            parts=list(struct.iter_unpack('bBBb',raw[at+1:at+1+4*raw[at]]))
        if parts!=list(map(tuple,record['details']['parts_y_tile_attr_x'])):raise ValueError(name)
        pieces = []
        for y, tile, attr, x in parts:
            start = 256*(tile & 1) + (tile & 254)
            pixels = np.concatenate((patterns[start], patterns[start+1]))
            errors = ((rgb[old[attr & 3, 1:], None, None] - rgb[installed[None,:,1:]])**2 * [3,5,2]).sum(-1)
            weights = np.bincount(pixels.flatten(), minlength=4)[1:]
            pal = int((weights @ errors.min(axis=2)).argmin())
            inks = np.r_[0, 1 + errors[:,pal,:].argmin(axis=1)]
            part = inks[pixels]
            packed = packed_tile(part[:8]) + packed_tile(part[8:])
            index = pairs.setdefault(packed, len(pairs))
            if index >= 128:
                raise ValueError("Arm and ship share a full sprite pattern table")
            pieces.append((y, 2*index+1, pal | (attr & 0xfc), x))
        poses.append(pieces)
        origins.append(record["id"])
    msx, z80 = cartridge("MSX", "gradius")
    masks = z80[0x4041:0x4051]
    for key, ref in (("segment_dx","delta_x"),("segment_dy","delta_y")):
        start=src[ref]["file_offset"]
        if bytes(schedule['solver_tables'][key]) != raw[start:start+32]:
            raise ValueError(ref)
    params=dict(arm_masks=masks, arm_weak=[weak],
                  arm_entry=[struct.unpack_from("<H", z80, 0x2efe)[0]],
                  arm_interval=[z80[0x3ff3]], arm_first_wait=[z80[0x3f8c]],
                  arm_seed=[z80[0x405a]], arm_initial_y=[z80[0x4054]], arm_initial_x=[z80[0x4056]],
                  arm_vulnerable_hp=[z80[0x4068+8]], arm_root_wait=[z80[0x4059]])
    return b"".join(pairs), poses, origins, params
