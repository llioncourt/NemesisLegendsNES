"""Seekable 4×4 field blocks and shared four-tile vertical slices for native flight."""
import struct


def packed_room(index):
    return index >= 1


def encode(columns, storage):
    # All pointers in a field live in a single 8 KiB VRC7 window. The CPU
    # fetches six block numbers and six vertical slices to rebuild one column.
    slices, blocks, strips = {}, {}, {}
    sequence = []
    for x in range(0, len(columns), 4):
        group = columns[x:x+4]
        if any(len(c) != 32 or c[25:31] != group[0][25:31] for c in group):
            raise ValueError(("Field attributes are not aligned on a PPU block", x))
        strip = []
        for band in range(6):
            y = 4 * band
            members = []
            for i in range(4):
                c = group[i] if i < len(group) else bytes(32)
                tiles = c[y:min(y+4,22)].ljust(4,b'\x00')
                wall = int.from_bytes(c[22:25],"little") >> y & 15
                key = tiles + bytes([wall])
                members.append(slices.setdefault(key, len(slices)))
            block = (*members,group[0][25+band])
            strip.append(blocks.setdefault(block,len(blocks)))
        sequence.append(strips.setdefault(tuple(strip),len(strips)))
    if len(blocks)>256 or len(sequence)>256:
        raise ValueError("Field requires another directly addressable block sheet")
    # Directory words address the low/high group pointer tables, the four
    # horizontal lanes of slice pointers, the attribute table, and overlays.
    data = bytearray(24)
    patches = []
    def put(payload):
        pos = len(data)
        data.extend(payload)
        return pos
    def words(offsets, plane):
        pos = put(bytes(len(offsets)))
        patches.extend((pos+i,off,plane) for i,off in enumerate(offsets))
        return pos
    vertical = put(b''.join(slices))
    stripe = put(b''.join(bytes(s) for s in strips))
    pointers = [stripe+6*n for n in sequence]
    dirs = [words(pointers,k) for k in range(2)]
    for lane in range(4):
        if len(slices)<=256:
            dirs.extend((put(bytes(b[lane] for b in blocks)),None))
        else:
            operands = [vertical+5*b[lane] for b in blocks]
            dirs.extend(words(operands,k) for k in range(2))
    dirs.append(put(bytes(b[-1] for b in blocks)))
    extra = bytes(c[31] for c in columns)
    dirs.append(put(extra) if any(extra) else None)
    bank, base = storage.add(bytes(len(data)))
    for pos, offset, plane in patches:
        data[pos] = (base+offset) >> (8*plane) & 255
    struct.pack_into('<12H',data,0,*(base+p if p is not None else 0 for p in dirs))
    storage.write(bank,base,data)
    return bank,base


def cartridge_column(read,bank,addr,x):
    if bank < 128:
        index,b = read(bank,addr+2*x,2)
        return read(b,0xc000+index*32,32)
    bank &= 127
    dirs = struct.unpack('<12H',read(bank,addr,24))
    def address(low,high,index):
        return read(bank,low+index,1)[0] | (read(bank,high+index,1)[0]<<8)
    strip = address(*dirs[:2],x//4)
    lane = 2+2*(x&3)
    output = bytearray(32)
    wall = 0
    for band,b in enumerate(read(bank,strip,6)):
        low,high=dirs[lane:lane+2]
        v=address(low,high,b) if high else addr+24+5*read(bank,low+b,1)[0]
        tiles = read(bank,v,5)
        output[4*band:4*band+4] = tiles[:4]
        wall |= tiles[4] << (4*band)
        output[25+band] = read(bank,dirs[10]+b,1)[0]
    output[22:25] = wall.to_bytes(3,'little')
    output[31] = read(bank,dirs[11]+x,1)[0] if dirs[11] else 0
    return bytes(output)
