"""Compile ROM-backed graphics and maps to PPU tiles, OAM and column records."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import json
import struct
import sys
from functools import lru_cache

import numpy as np
from PIL import Image

GAME = Path(__file__).resolve().parents[1]
BASE = GAME.parent
sys.path.insert(1, str(BASE / "tools"))
import vendor_patches
vendor_patches.check()
from asset_nes_banked import unpack_ppu
from asset_nes_classic import compose
from graphics import palette_nes, tiles_nes

RGB = palette_nes().astype(np.uint8)
CORPUS = json.loads((BASE / "config/corpus.json").read_bytes())
SHIP_STATES = (
    "reto-a", "reto-b", "tilt-a", "tilt-b", "retorno-reto-a", "retorno-reto-b",
    "retorno-tilt-a", "retorno-tilt-b", "campo-reto-a", "campo-reto-b",
    "campo-tilt-a", "campo-tilt-b", "explosao-88", "explosao-89", "explosao-8a",
    "tiro-frontal", "onda-1", "onda-2", "onda-3",
) + tuple(f"laser-{i}-{k}" for i in range(1, 6) for k in range(2))


def cartridge(platform, game):
    row, = [r for r in CORPUS if r["platform"] == platform and r["game"] == game]
    raw = (BASE / row["rom"]).read_bytes()
    if sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError(f"ROM changed: {row['name']}")
    return row, raw


def catalogue(row, section):
    path = BASE / ("Base" + row["platform"]) / "AssetsROM" / row["id"]
    obj = json.loads((path / f"index-{section}.json").read_bytes())
    if obj["sha256"] != row["sha256"]:
        raise ValueError(path)
    return obj["assets"]


def packed_tile(pixels):
    p = np.asarray(pixels, dtype=np.uint8)
    return np.packbits(np.vstack((p & 1, (p >> 1) & 1)), axis=1).tobytes()


def encode_background(image, *, max_tiles=256):
    """Assign four NES attribute palettes to actual 16x16 quadrants of an MSX map."""
    image = image.convert("RGB")
    width, height = image.size
    if height % 16 or width % 8:
        raise ValueError(image.size)
    padded = Image.new("RGB", ((width + 31) // 32 * 32, height))
    padded.paste(image)
    colors_image = padded.convert("P", palette=Image.Palette.ADAPTIVE, colors=32,
                                  dither=Image.Dither.NONE)
    colors = np.array(colors_image.getpalette(), dtype=np.int32).reshape(-1, 3)[:max(colors_image.getdata())+1]
    pixels = np.asarray(colors_image)
    h, w = pixels.shape
    tiles = pixels.reshape(h//8, 8, w//8, 8).transpose(0, 2, 1, 3)
    blocks = pixels.reshape(h//16, 16, w//16, 16).transpose(0, 2, 1, 3).reshape(-1, 256)
    hist = np.zeros((len(blocks), len(colors)), dtype=np.int32)
    np.add.at(hist, (np.arange(len(blocks))[:,None], blocks), 1)
    distinct, inverse, weights = np.unique(hist, axis=0, return_inverse=True, return_counts=True)
    differences = colors[:,None,:] - RGB.astype(np.int32)[None,:,:]
    errors = np.sum(differences ** 2 * [3, 5, 2], axis=2)
    legal = [i for i in range(64) if i % 16 < 13 and i not in (0x20,)]
    # NES black is the universal background color, including transparent MSX color 0.
    best = [min(legal + [15], key=lambda j: int(e[j])) for e in errors]
    candidates = sorted(set(best) - {15})
    n = min(3, len(candidates))
    palettes = [(15, *v, *([15]*(3-n))) for v in combinations(candidates, n)]
    palette_errors = np.array([errors[:,p].min(axis=1) for p in palettes])
    costs = distinct.astype(np.int64) @ palette_errors.T
    chosen = [int(np.argmin(weights @ costs))]
    for _ in range(2):
        previous = costs[:,chosen].min(axis=1)
        chosen.append(int(np.argmin(weights @ np.minimum(previous[:,None], costs))))
    used = [palettes[i] for i in chosen]
    assigned = np.argmin(costs[:,chosen], axis=1)[inverse].reshape(h//16,w//16)
    expanded = np.repeat(np.repeat(assigned, 2, axis=0), 2, axis=1)
    remap = np.array([errors[:,p].argmin(axis=1) for p in used], dtype=np.uint8)
    mapped = remap[expanded[:,:,None,None], tiles]
    patterns = {bytes(16): 0}
    grid = np.zeros(tiles.shape[:2],dtype=np.uint8 if max_tiles==256 else np.uint16)
    for (y,x) in np.ndindex(grid.shape):
        value = packed_tile(mapped[y,x])
        if value not in patterns:
            if max_tiles is not None and len(patterns) >= max_tiles:
                raise ValueError(f"{image.size}: map requires more than {max_tiles} BG tiles")
            patterns[value] = len(patterns)
        grid[y,x] = patterns[value]
    from hud import panel_palette
    return grid, assigned, b"".join(patterns).ljust(4096,b"\0"), bytes(sum((list(p) for p in used), []))+panel_palette()


@lru_cache(maxsize=1)
def sequel_readers():
    # These two original disassemblies ship different 'paginas' and 'cartucho'
    # modules. Load the sequel's readers together without leaking aliases.
    directory=BASE/"vendor/msx-gradius2/tools"
    names={p.stem for p in directory.glob("*.py")}
    saved={n:sys.modules.pop(n) for n in names if n in sys.modules}
    old_path=sys.path[:]
    try:
        sys.path.insert(0,str(directory))
        import bloques, dibuja, titulo, vram
        return bloques, dibuja, titulo, vram
    finally:
        for n in names:sys.modules.pop(n,None)
        sys.modules.update(saved)
        sys.path[:]=old_path


def pack_columns(tiles,attributes,walls):
    width=walls.shape[1]
    columns = []
    for x in range(width):
        attrs = bytearray()
        for y in range(0,12,2):
            value = 0
            for dy,dx,shift in ((0,0,0),(0,1,2),(1,0,4),(1,1,6)):
                if y+dy < attributes.shape[0]:
                    value |= int(attributes[y+dy, (x//4)*2+dx]) << shift
            attrs.append(value)
        attrs[-1] |= 0xf0  # HUD uses palette 3 on tile rows 26 and 27.
        collision = sum(int(v) << k for k,v in enumerate(walls[:,x]))
        columns.append(bytes(tiles[:,x])+collision.to_bytes(3,'little')+attrs+b"\0")
    return columns


def first_nemesis():
    row, raw = cartridge("MSX", "gradius")
    sys.path.insert(0, str(BASE / "vendor/msx-gradius/tools"))
    import graficos
    root = BASE / "BaseMSX/AssetsROM" / row["id"]
    from flight_routes import route_tables
    routes=route_tables(raw)
    for slot in range(1, 13):
        grid = graficos.mapa_de_la_fase(raw, slot)
        saved = json.loads((root / f"mapas/fase-{slot:02}.json").read_bytes())
        if grid != saved:
            raise ValueError(f"Mapa MSX {slot}")
        moai_runtime=[];moai_sources=[];moai_forms=[]
        if slot == 3:
            saved = json.loads((root / "mapas/fase-03-moais.json").read_bytes())
            grid = saved["tiles"]
        # The sky generator loops on 32 columns beyond the scripted map. The
        # catalogue stores one 256-column period in stage six. Build to its actual stop.
        end=routes['end_lo'][slot-1]+256*routes['end_hi'][slot-1]
        for x in range(len(grid[0]),end+(1 if slot==3 else 2)):
            for y,value in enumerate(graficos.columna_de_estrellas(raw,x)):
                grid[y].append(value)
        vram = graficos.caracteres_de_la_fase(raw, slot)
        width = len(grid[0])
        ids = np.array(grid)
        # Carry from p02:$98FF. Values $01..$76 are solid in all rooms.
        walls = (ids > 0) & (ids < 0x77)
        if slot == 3:
            from moai_art import moai_field
            graphics,moai_runtime,moai_sources,moai_forms=moai_field(saved,vram,graficos)
            tiles,attributes,chr_bg,palette,walls=graphics
        else:
            image=graficos.dibuja_mapa(vram,grid)
            from g2_fields import FIELDS, field_background
            if slot in FIELDS:
                # Gradius II art standard (g2_fields.py), one field at a time.
                tiles,attributes,chr_bg,palette=field_background(slot,image,graficos.PALETA)
            else:
                tiles,attributes,chr_bg,palette=encode_background(image)
            if slot==4:walls |= (ids>=0xba)&(ids<0xc6)
        columns = pack_columns(tiles,attributes,walls)
        if len(columns)!=width:
            raise ValueError(("Map column count",slot,width,len(columns)))
        yield dict(slot=slot, rom=row["sha256"], columns=columns, chr=chr_bg,
                   palette=palette, width=width, grid=grid,moais=moai_runtime,moai_sources=moai_sources,moai_forms=moai_forms)


def fleet_sources():
    original,_=cartridge("NES","salamander")
    fusion,raw=cartridge("MSX","salamander")
    references=[]
    for a in catalogue(fusion,"naves-duplas"):
        if a.get("role")!="player.combined":continue
        if sha256((BASE/a["file"]).read_bytes()).hexdigest()!=a["sha256"]:raise ValueError(a["file"])
        ranges=[]
        for src in a["source"]:
            off,size=src["file_offset"],src["length"]
            material=raw[off:off+size]
            if len(material)!=size:raise ValueError(a["id"])
            ranges.append([off,size,sha256(material).hexdigest()])
        references.append({"id":a["id"],"file":a["file"],"sha256":a["sha256"],"rom_ranges":ranges})
    if len(references)!=22:raise ValueError("MSX combined ship reference poses")
    return {"chapters":["Nemesis","Nemesis 2","Salamander","Nemesis 3"],
            "player_1":"Vic Viper","player_2":"Lord British","individual_art":original["id"],
            "individual_sha256":original["sha256"],"combined_ship":{"chapter":"Salamander",
            "status":"22 poses catalogadas no MSX; 3 poses de voo por orientação reconstruídas no NES",
            "source_sha256":fusion["sha256"],"poses":references}}


def player_art():
    row, raw = cartridge("NES", "salamander")
    if row["region"] != "USA":
        raise ValueError("A frota usa Life Force (USA)")
    assets = catalogue(row, "naves-jogaveis")
    indexed = {(a["details"]["axis"],a["details"]["player"],a["details"]["state"]):a
               for a in assets if a["category"] in ("naves", "tiros", "efeitos")}
    tables, poses, palettes, evidence = [], [], [], []
    for axis in ("horizontal", "vertical"):
        directions = ("subida","descida") if axis=="horizontal" else ("esquerda","direita")
        streams = indexed[(axis,1,"reto-a")]["source"]["stages"][0]
        bank = bytearray(8192)
        for load in streams["graphics"]["streams"]:
            offset, length = load["file_offset"],load["length"]
            chunks, used = unpack_ppu(raw,offset,offset+length)
            if used != length:
                raise ValueError(load)
            for dest, data in chunks:
                if dest < 8192:
                    count = min(len(data),8192-dest)
                    bank[dest:dest+count] = data[:count]
        pal = bytearray([15]*16)
        address = streams["record"]["stage_palette"]+12
        for i in range(4):
            pal[4*i+1:4*i+4] = raw[address+3*i:address+3*i+3]
        palettes.append(bytes(pal))
        pairs = {bytes(32):0}
        axis_poses = []
        for player in (1,2):
            for state in SHIP_STATES:
                state = state.replace("tilt-a", directions[0]).replace("tilt-b", directions[1])
                item = indexed[axis,player,state]
                src = item["source"]["stages"][0]
                pieces = []
                for dy,tile,attr,dx in src["pieces_y_tile_attribute_x"]:
                    offset = ((tile&1)*256 + (tile&254))*16
                    pair = bytes(bank[offset:offset+32])
                    index = pairs.setdefault(pair,len(pairs))
                    if index >= 128:
                        raise ValueError("CHR de sprites excedeu 4 KiB")
                    # 8x16 mode: bit 0 selects the upper PPU pattern table.
                    pieces.append((dy,2*index+1,attr,dx))
                axis_poses.append(pieces)
                evidence.append((axis,player,state,item["file"],item["sha256"],src["record"]["file_offset"]))
        tables.append(b"".join(pairs))
        poses.extend(axis_poses)
    return tables, poses, palettes, evidence


def prove_players(tables, poses, palettes, evidence):
    """Recompose the repacked hardware tiles and compare RGBA to every archived pose."""
    comparisons = []
    for i,(pieces,(axis,player,state,file,digest,address)) in enumerate(zip(poses,evidence,strict=True)):
        which = int(axis=="vertical")
        bank = bytes(4096)+tables[which].ljust(4096,b"\0")
        image = compose(pieces,tiles_nes(bank),np.frombuffer(palettes[which],np.uint8),RGB)
        src = BASE/file
        original = Image.open(src).convert("RGBA")
        if sha256(src.read_bytes()).hexdigest()!=digest or image.size != original.size or image.tobytes()!=original.tobytes():
            raise ValueError(f"Reconstituição de {file}")
        comparisons.append({"axis":axis,"player":player,"pose":state,"source":file,"record_offset":address})
    return comparisons
