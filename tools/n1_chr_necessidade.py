"""Count the CHR that the missing first-Nemesis producers need, room by room.

Every picture is drawn from the original cartridges exactly as the stages that
already have the same object draw it (cannons: the Gradius II turret of stages
5, 7 and 8; hatches, launchers and prizes: the MSX characters of the stage, as
stage 4 and stage 7 do). Each picture is cut into the 8x16 cells of the NES
sprite format and the cells are deduplicated with the four OAM flips. It also
measures how many pairs are still free in the pattern windows each room maps.

  python tools/n1_chr_necessidade.py [ROM]
"""
import struct
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Jogo" / "src"))
sys.path.insert(1, str(ROOT / "tools"))
sys.path.insert(2, str(ROOT / "vendor" / "msx-gradius" / "tools"))
from assets import cartridge  # noqa: E402
from asset_rom import sprite16, tms_pose  # noqa: E402
from asset_tile_layers import tile_image  # noqa: E402
from enemy_art import formation  # noqa: E402
from n1_formations import Msx, formations  # noqa: E402
import graficos as g  # noqa: E402


def cells_of(image):
    a = np.asarray(image.convert("RGBA"))
    h = (a.shape[0] + 15)//16*16
    w = (a.shape[1] + 7)//8*8
    pad = np.zeros((h, w, 4), np.uint8)
    pad[:a.shape[0], :a.shape[1]] = a
    pad[pad[:, :, 3] == 0] = 0
    for y in range(0, h, 16):
        for x in range(0, w, 8):
            part = pad[y:y+16, x:x+8]
            if part[:, :, 3].any():
                yield part


def distinct(images):
    seen = set()
    for im in images:
        for part in cells_of(im):
            keys = {part.tobytes(), part[:, ::-1].tobytes(), part[::-1].tobytes(), part[::-1, ::-1].tobytes()}
            if not keys & seen:
                seen.add(part.tobytes())
    return len(seen)


def stage_vram(m, raw, stage):
    v = g.caracteres_de_la_fase(raw, stage)
    directory = m.word(0x425a)
    for j in (0, 3):
        src, tile = struct.unpack_from("<HB", raw, m.at(directory + 6*stage + j))
        g.descomprime(raw, v, g.banco_de(src, g.GRAFICOS), src, 0x1800 + 8*tile)
    return bytes(v)


def char_block(m, v, addr, width, height, row, bank=None):
    cells = np.array(m.block(addr, width*height, bank), np.uint8).reshape(height, width)
    return tile_image(v, cells, row, g.PALETA, True)


def flier_art(raw):
    from assets import cartridge as cart
    from stone_field import curve_frames, tracker_frames
    row, _ = cart("MSX", "gradius")
    patterns = [raw[p - 0x4000] for p in (0xa877, 0xa881, 0xa89d)]
    return [im for _, im in curve_frames()] + [im for _, im in tracker_frames(row, raw, patterns)]


def cannon_art():
    return [formation(9, n, attr, 2)[1] for attr in (0, 128) for n in range(0x22, 0x1d, -1)]


def hatch_art(m, raw, stage, f):
    v = stage_vram(m, raw, stage)
    base = m.operand(0x61f7, 0x21)
    rows = {b["kind"]: b["y"] for b in f["stages"][stage]["background"]}
    art = []
    for kind, row in rows.items():
        for state in range(2):
            index = 2*(kind - 1) + state
            if stage == 2 and index >= 2:
                index += 12
            addr = m.word(base + 2*index)
            art.append(char_block(m, v, addr, 4, 4, row//8))
    table = m.operand(0x48cb, 0x01)
    for n in sorted(set(m.block(m.operand(0x5ef6, 0x21), 8))):
        addr = 0x8000 + ((table + 4*n) & 8191)
        art.append(char_block(m, v, addr, 2, 2, 10, bank=5))
    return art


def launcher_art(m, raw, stage):
    v = stage_vram(m, raw, stage)
    entries = m.block(m.operand(0x8e8e, 0x21), 10)
    art = []
    for i in range(5):
        counter = 5 - i
        art.append(char_block(m, v, m.word(0x902f) + 4*counter, 2, 2 if counter == 3 else 1, entries[2*i]//8))
    for op in (0x48ea, 0x48ef):
        cells = np.array([[m.byte(op+1), m.byte(op+1)+1]], np.uint8)
        art.append(tile_image(v, cells, entries[0]//8, g.PALETA, True))
    return art


def prize_art(m, raw, stage):
    v = stage_vram(m, raw, stage)
    table = m.operand(0x48cb, 0x01)
    art = []
    for drawing in (0x37, 0x38):
        addr = 0x8000 + ((table + 4*drawing) & 8191)
        art.append(char_block(m, v, addr, 2, 2, 10, bank=5))
    for pattern in range(0xe0, 0x100, 4):
        art.append(tms_pose([(0, 0, sprite16(v, pattern), 8)], g.PALETA))
    return art


def free_pairs(rom, pages):
    chr0 = 16 + 512*1024
    sheet = b"".join(rom[chr0+1024*p:chr0+1024*(p+1)] for p in pages)
    return sum(1 for n in range(len(sheet)//32) if not any(sheet[32*n:32*n+32]))


def main():
    m = Msx()
    _, raw = cartridge("MSX", "gradius")
    f = formations()
    rooms = {0: 1, 1: 2, 2: 3, 3: 4, 8: 9, 9: 10, 10: 11, 11: 12}
    need = {}
    for room, stage in rooms.items():
        s = f["stages"][stage]
        row = {}
        if stage == 1:
            row["par e fila"] = (sum(bin(x & 3).count("1") for x in s["sectors"]), distinct(flier_art(raw)))
        if s.get("cannons"):
            row["canhões"] = (len(s["cannons"]), distinct(cannon_art()))
        if isinstance(s.get("background"), list) and s["background"] and stage != 3:
            row["escotilhas"] = (len(s["background"]), distinct(hatch_art(m, raw, stage, f)))
        if stage == 1:
            row["lançadores"] = (5, distinct(launcher_art(m, raw, stage)))
        if s.get("prizes"):
            row["prêmios"] = (len(s["prizes"]), distinct(prize_art(m, raw, stage)))
        need[room] = row
    total = {}
    print("| Sala (fase) | Item | Objetos no MSX | Pares 8x16 novos |")
    print("|---|---|---|---|")
    for room, row in need.items():
        for item, (count, pairs) in row.items():
            print(f"| {room} ({rooms[room]}) | {item} | {count} | {pairs} |")
            total[room] = total.get(room, 0) + pairs
    print()
    print("| Sala | Pares por sala | Bytes de CHR |")
    print("|---|---|---|")
    for room, pairs in total.items():
        print(f"| {room} | {pairs} | {32*pairs} |")
    if len(sys.argv) > 1:
        rom = Path(sys.argv[1]).read_bytes()
        print("\nPares livres nas janelas mapeadas (fundo da sala + sprites comuns 32-35):")
        for room, pages in {0: (76, 77, 78, 79), 1: (80, 81, 82, 79), 2: (83, 84, 85, 79), 3: (86, 87, 88, 79),
                            8: (101, 102, 103, 79), 9: (105, 102, 103, 79), 10: (106, 102, 103, 79),
                            11: (107, 102, 103, 79)}.items():
            print(f"  sala {room}: fundo {free_pairs(rom, pages)}, sprites {free_pairs(rom, range(32, 36))}")


if __name__ == "__main__":
    main()
