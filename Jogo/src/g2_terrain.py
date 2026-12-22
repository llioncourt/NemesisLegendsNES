"""Restyle the flight terrain of Nemesis and Nemesis 2 in the Gradius II (Famicom) manner.

The rooms arrive here already converted from the MSX maps (tile grid, 16x16
attributes, patterns and palettes chosen by nearest colour). This pass keeps
every tile number, every silhouette (opaque pixel) and every map record
length, and redraws the look with the rules measured on Gradius II:

* one ramp per palette, slot 1 light, slot 2 mid, slot 3 dark;
* the dark slot rims the silhouettes, as a coloured shadow, not black;
* bodies in the mid tone, the brightest MSX ink as highlight, no dithering;
* each 16x16 block takes the ramp of its dominant material.

A tile keeps one drawing wherever it is used: its tones are the majority of
the tones computed for each of its cells on the whole map. Rooms that share a
CHR page (identical pages before this pass) vote together, so they still
share it afterwards. The attribute of a block depends only on the cells of
that block, so the packed fields keep their block count.
"""
from collections import Counter, defaultdict
import os
import pickle

import numpy as np

from assets import RGB

ROWS = 22
TERRAIN_TILES = 190      # tiles 190/191 carry the burst pair, 192-255 the HUD
GREY = 0

# Gradius II ramps by material: (light, mid, dark). Hue columns of the NES
# palette; the grey ramp is the rock ramp of Gradius II stages 4 and 5.
RAMPS = {
    0: (0x20, 0x10, 0x00),   # rock, bone, white stone: Gradius II stages 4-5
    1: (0x31, 0x11, 0x01),
    2: (0x32, 0x12, 0x02),   # Gradius II stage 3 crystal blue
    3: (0x33, 0x13, 0x03),
    4: (0x34, 0x14, 0x04),   # Gradius II crystal magenta
    5: (0x25, 0x15, 0x05),
    6: (0x26, 0x16, 0x06),
    7: (0x27, 0x17, 0x07),   # Gradius II stages 2 and 4
    8: (0x38, 0x18, 0x08),   # Gradius II stage 5
    9: (0x29, 0x19, 0x09),
    10: (0x2A, 0x1A, 0x09),  # Gradius II stage 1 green, dark olive rim
    11: (0x2B, 0x1B, 0x0B),
    12: (0x2C, 0x1C, 0x0C),
}

LUMA = RGB.astype(np.int32) @ np.array([3, 6, 1])


def ramp(fam_, bright):
    """Ramp of a material; pale MSX materials take the ramp one step lighter."""
    light, mid, dark = RAMPS[fam_]
    if bright and fam_ != GREY:
        col = fam_
        return (0x30 + col, 0x20 + col, 0x10 + col)
    return (light, mid, dark)


def family(code):
    """Material family of an NES colour: 0 grey, 1-12 hue column."""
    code &= 63
    col = code & 15
    if col in (0, 13, 14, 15) or code in (0x30, 0x20):
        return GREY
    if code >= 0x30:
        # Pastels read as white unless strongly tinted.
        r, g, b = RGB[code].astype(int)
        if max(r, g, b) - min(r, g, b) < 60:
            return GREY
    return col


def decode(room):
    cols = room["columns"]
    width = len(cols)
    tiles = np.array([list(c[:ROWS]) for c in cols], np.int32).T
    pal = np.zeros((ROWS, width), np.int32)
    for x, c in enumerate(cols):
        attrs = c[25:31]
        for y in range(ROWS):
            by, bx = y // 2, x // 2
            shift = (0, 2, 4, 6)[(by % 2) * 2 + bx % 2]
            pal[y, x] = (attrs[by // 2] >> shift) & 3
    return tiles, pal


def pixels(pattern):
    b = np.frombuffer(bytes(pattern), np.uint8)
    lo = np.unpackbits(b[:8]).reshape(8, 8)
    hi = np.unpackbits(b[8:16]).reshape(8, 8)
    return (lo + 2 * hi).astype(np.uint8)


def pattern(px):
    px = np.asarray(px, np.uint8)
    return np.packbits(np.vstack((px & 1, (px >> 1) & 1)), axis=1).tobytes()


class Sheet:
    """The CHR pages a room shows, with the column range where each is live."""

    def __init__(self, room):
        self.room = room
        self.split = room.get("planet_split") if "planet_upper" in room else None

    def key(self, t, x):
        """(page name, index) of tile t drawn at map column x."""
        if t >= 192:
            return ("fourth", t - 192)
        if self.split is not None and 128 <= t < 190 and x >= self.split + 33:
            return ("upper", t - 128)
        return ("chr", t)

    def keys(self, t, x):
        """Every page copy of t that can be on screen at column x."""
        out = [self.key(t, x)]
        if self.split is not None and 128 <= t < 190 and self.split <= x < self.split + 33:
            out.append(("upper", t - 128))
            out.append(("chr", t))
        return set(out)

    def data(self, name):
        if name == "chr":
            return self.room["chr"]
        if name == "upper":
            return self.room.get("planet_upper")
        return self.room.get("field_fourth") or self.room.get("cr_fourth")

    def pattern(self, key):
        name, i = key
        return self.data(name)[16 * i:16 * i + 16]


def render_codes(room, sheet, tiles, pal):
    """NES colour code of every map pixel, as the room shows it today."""
    h, w = tiles.shape
    codes = np.full((h * 8, w * 8), room["palette"][0] & 63, np.uint8)
    slots = np.zeros((h * 8, w * 8), np.uint8)
    palette = np.frombuffer(room["palette"], np.uint8) & 63
    cache = {}
    for x in range(w):
        for y in range(h):
            t = int(tiles[y, x])
            k = sheet.key(t, x)
            if k not in cache:
                cache[k] = pixels(sheet.pattern(k))
            px = cache[k]
            slots[y * 8:y * 8 + 8, x * 8:x * 8 + 8] = px
            p = int(pal[y, x])
            colours = palette[4 * p:4 * p + 4].copy()
            colours[0] = palette[0]
            codes[y * 8:y * 8 + 8, x * 8:x * 8 + 8] = colours[px]
    return codes, slots


def shift(a, dy, dx, fill):
    out = np.full_like(a, fill)
    h, w = a.shape
    ys, yd = (slice(0, h - dy), slice(dy, h)) if dy >= 0 else (slice(-dy, h), slice(0, h + dy))
    xs, xd = (slice(0, w - dx), slice(dx, w)) if dx >= 0 else (slice(-dx, w), slice(0, w + dx))
    out[yd, xd] = a[ys, xs]
    return out


def distance_to_backdrop(opaque, limit=4):
    """4-neighbour steps from each opaque pixel to the nearest backdrop pixel."""
    dist = np.where(opaque, limit, 0).astype(np.int32)
    edge = opaque & ~(shift(opaque, 1, 0, True) & shift(opaque, -1, 0, True)
                      & shift(opaque, 0, 1, True) & shift(opaque, 0, -1, True))
    dist[edge] = 1
    frontier = edge
    for d in range(2, limit):
        grown = (shift(frontier, 1, 0, False) | shift(frontier, -1, 0, False)
                 | shift(frontier, 0, 1, False) | shift(frontier, 0, -1, False))
        frontier = grown & opaque & (dist == limit)
        dist[frontier] = d
    return dist


def tone_map(codes, slots):
    """Gradius II tones (0 backdrop, 1 light, 2 mid, 3 dark) for every pixel."""
    opaque = slots != 0
    dist = distance_to_backdrop(opaque)
    interior = dist >= 2
    near = interior.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            near |= shift(interior, dy, dx, False)
    rim = (dist == 1) & near
    # Light from above: the row under a top surface of a mass.
    top_lit = opaque & interior & shift(opaque, 1, 0, True) & ~shift(opaque, 2, 0, True)
    luma = LUMA[codes]
    tones = np.where(opaque, 2, 0).astype(np.uint8)
    h, w = codes.shape
    for y in range(0, h, 8):
        for x in range(0, w, 8):
            sl = (slice(y, y + 8), slice(x, x + 8))
            o = opaque[sl]
            if not o.any():
                continue
            l = luma[sl]
            inks, counts = np.unique(l[o], return_counts=True)
            cell = tones[sl]
            if len(inks) >= 3:
                cell[o & (l == inks[0])] = 3
            if len(inks) >= 2 and counts[-1] <= 0.6 * o.sum():
                cell[o & (l == inks[-1])] = 1
            else:
                bright = o & (l == inks[-1])
                cell[bright & (top_lit[sl] | (dist[sl] >= 3) & (len(inks) >= 2))] = 1
    tones[rim] = 3
    return tones


def quadrant_families(codes, tones, h, w):
    """Pixel count of each material family in every 16x16 block."""
    fam = np.vectorize(family)(np.arange(64))
    out = np.zeros((h // 2 + h % 2, (w + 1) // 2, 13), np.int64)
    f = fam[codes]
    opaque = tones != 0
    for by in range(out.shape[0]):
        for bx in range(out.shape[1]):
            sl = (slice(16 * by, 16 * by + 16), slice(16 * bx, 16 * bx + 16))
            o = opaque[sl]
            if o.any():
                out[by, bx] = np.bincount(f[sl][o], minlength=13)
    return out


def choose_ramps(weights):
    """Three material families for the room, most covered first."""
    total = weights.reshape(-1, 13).sum(axis=0)
    order = [int(i) for i in np.argsort(-total, kind="stable") if total[i] > 0]
    chosen = order[:3]
    while len(chosen) < 3:
        chosen.append(chosen[-1] if chosen else GREY)
    return chosen


def nearest_family(f, chosen):
    """Closest chosen family to f on the NES hue wheel; grey to the palest ramp."""
    if f in chosen:
        return chosen.index(f)
    if f == GREY:
        def chroma(k):
            r, g, b = RGB[RAMPS[chosen[k]][0]].astype(int)
            return (max(r, g, b) - min(r, g, b), k)
        return min(range(len(chosen)), key=chroma)
    def dist(a, b):
        if a == GREY or b == GREY:
            return 6 if a != b else 0
        d = abs(a - b) % 12
        return min(d, 12 - d)
    return min(range(len(chosen)), key=lambda k: (dist(f, chosen[k]), k))


def unit(sheet, key):
    """Bytes of the CHR unit that holds a tile; equal units are shared pages."""
    name, i = key
    data = sheet.data(name)
    if name == "chr":
        span = (0, 1024) if i < 64 else (1024, 3072)
        return ("chr", bytes(data[span[0]:span[1]]), i)
    return (name, bytes(data), i)


def runtime_tones(px):
    """Tones of a tile drawn only at run time: slots sorted dark to light."""
    used = sorted(int(v) for v in np.unique(px) if v)
    order = {1: [2], 2: [2, 1], 3: [3, 2, 1]}[len(used)] if used else []
    lut = np.zeros(4, np.uint8)
    for s, t in zip(used, order):
        lut[s] = t
    return lut[px]


def block_keys(room, w):
    """Identity of every 32x32 area as the packed field stores it."""
    cols = room["columns"]
    keys = {}
    for gx in range(0, w, 4):
        group = cols[gx:gx + 4]
        for band in range(6):
            tiles = b"".join(c[4 * band:min(4 * band + 4, ROWS)] for c in group)
            walls = b"".join(bytes([int.from_bytes(c[22:25], "little") >> (4 * band) & 15]) for c in group)
            keys[gx // 4, band] = (tiles, walls, group[0][25 + band])
    return keys


def tile_material(hist):
    """Material family of a drawing: grey unless coloured inks are the majority."""
    total = hist.sum()
    if not total:
        return GREY
    hue = hist.copy()
    hue[GREY] = 0
    return int(hue.argmax()) if hue.sum() * 2 >= total else GREY


def assign_materials(tiles, pal, sheet, keep, material_of, weights):
    """New palette of every 16x16 block: the ramp of its dominant material.

    material_of gives the material family of a tile copy under one of the
    room's old palettes; weights its opaque pixel count.
    """
    h, w = tiles.shape
    qh, qw = (h + 1) // 2, (w + 1) // 2
    hist = np.zeros((qh, qw, 13), np.int64)
    for x in range(w):
        for y in range(h):
            k = sheet.key(int(tiles[y, x]), x)
            m = material_of.get((k, int(pal[y, x])))
            if m is not None:
                hist[y // 2, x // 2, m] += weights[k]
    old = pal[::2, ::2][:qh, :qw]
    free = [p for p in range(3) if p not in keep]
    open_q = np.isin(old, free)
    mass = hist.sum(axis=2)
    dominant = hist.argmax(axis=2)
    votes = Counter()
    for by, bx in zip(*np.nonzero(open_q & (mass >= 16))):
        votes[int(dominant[by, bx])] += 1
    chosen = [fam_ for fam_, _ in votes.most_common(len(free))]
    if not chosen:
        chosen = [GREY]
    while len(chosen) < len(free):
        chosen.append(chosen[0])
    material = {p: chosen[k] for k, p in enumerate(free)}
    fold = np.zeros((13, len(free)), np.int64)
    for fam_ in range(13):
        fold[fam_, nearest_family(fam_, chosen)] = 1
    folded = hist @ fold
    new = old.copy()
    pick = np.array(free)[folded.argmax(axis=2)]
    move = open_q & (mass > 0)
    new[move] = pick[move]
    return new, material


def write_attributes(room, quad, keep_hud=True):
    """Store the 16x16 block palettes back in the column records."""
    cols = [bytearray(c) for c in room["columns"]]
    qh, qw = quad.shape
    for x, c in enumerate(cols):
        bx = x // 2
        for k in range(6):
            value = c[25 + k]
            for dy in range(2):
                by = 2 * k + dy
                if by >= qh:
                    continue
                sh = (dy * 2 + bx % 2) * 2
                value = (value & ~(3 << sh)) | (int(quad[by, bx]) << sh)
            c[25 + k] = value
    room["columns"] = [bytes(c) for c in cols]


def restyle_rooms(rooms, protected=None):
    """Redraw the terrain tiles, BG palettes and block palettes of rooms 0-27."""
    dump = os.environ.get("NL_G2_DUMP")
    if dump:
        with open(dump, "wb") as f:
            pickle.dump(rooms[:28], f)
    protected = protected or {}
    fam = np.array([family(c) for c in range(64)])
    votes = defaultdict(lambda: np.zeros((8, 8, 4), np.int64))
    inks = defaultdict(lambda: np.zeros(13, np.int64))
    plans = []
    level = np.array([c >> 4 for c in range(64)])
    for index, room in enumerate(rooms[:28]):
        sheet = Sheet(room)
        tiles, pal = decode(room)
        codes, slots = render_codes(room, sheet, tiles, pal)
        tones = tone_map(codes, slots)
        keep = set(protected.get(index, ()))
        h, w = tiles.shape
        cells = defaultdict(list)
        for x in range(w):
            for y in range(h):
                if int(pal[y, x]) in keep:
                    continue
                for k in sheet.keys(int(tiles[y, x]), x):
                    cells[k].append((y, x))
        light = defaultdict(lambda: np.zeros(2, np.int64))
        for k, where in cells.items():
            acc = votes[unit(sheet, k)]
            for y, x in where:
                block = tones[y * 8:y * 8 + 8, x * 8:x * 8 + 8]
                np.add.at(acc, (np.arange(8)[:, None], np.arange(8)[None, :], block), 1)
                o = block != 0
                p = int(pal[y, x])
                seen = codes[y * 8:y * 8 + 8, x * 8:x * 8 + 8][o]
                inks[unit(sheet, k), bytes(room["palette"][4 * p + 1:4 * p + 4])] += np.bincount(fam[seen], minlength=13)
                for f_, lv in zip(fam[seen], level[seen]):
                    light[int(f_)] += (int(lv), 1)
        plans.append(dict(room=room, sheet=sheet, keep=keep, cells=cells, tiles=tiles, pal=pal, light=light))
    report = []
    for index, plan in enumerate(plans):
        room, sheet, tiles, pal = plan["room"], plan["sheet"], plan["tiles"], plan["pal"]
        h, w = tiles.shape
        material_of = {}
        for k in plan["cells"]:
            for p in range(3):
                key = (unit(sheet, k), bytes(room["palette"][4 * p + 1:4 * p + 4]))
                if key in inks:
                    material_of[k, p] = tile_material(inks[key])
        weights = {k: int((pixels(sheet.pattern(k)) != 0).sum()) for k in plan["cells"]}
        quad, material = assign_materials(tiles, pal, sheet, plan["keep"], material_of, weights)
        # One decision per stored 32x32 block, so packed fields keep their size.
        keys = block_keys(room, w)
        tally = defaultdict(Counter)
        spots = []
        for (gx, band), key in keys.items():
            for dy in range(2):
                for dx in range(2):
                    by, bx = 2 * band + dy, 2 * gx + dx
                    if by < quad.shape[0] and bx < quad.shape[1]:
                        tally[key, dy, dx][int(quad[by, bx])] += 1
                        spots.append((key, dy, dx, by, bx))
        for key, dy, dx, by, bx in spots:
            quad[by, bx] = tally[key, dy, dx].most_common(1)[0][0]
        pages = {name: bytearray(sheet.data(name)) for name in ("chr", "upper", "fourth")
                 if sheet.data(name) is not None}
        changed = 0
        for k in plan["cells"]:
            name, i = k
            acc = votes[unit(sheet, k)]
            old = pixels(sheet.pattern(k))
            if acc[:, :, 1:].sum() == 0:
                continue
            # Prefer mid, then dark, then light on ties; the opaque mask is kept.
            choice = np.array([2, 3, 1], np.uint8)[acc[:, :, [2, 3, 1]].argmax(axis=2)]
            new = np.where(old != 0, choice, 0).astype(np.uint8)
            pages[name][16 * i:16 * i + 16] = pattern(new)
            changed += 1
        for ref in room.get("field_references", ()):
            k = sheet.key(ref, 0)
            if k in plan["cells"]:
                continue
            name, i = k
            old = pixels(sheet.pattern(k))
            if old.any():
                pages[name][16 * i:16 * i + 16] = pattern(runtime_tones(old))
                changed += 1
        palette = bytearray(room["palette"])
        ramps = {}
        for p, fam_ in material.items():
            lv, n = plan["light"].get(fam_, (0, 0))
            ramps[p] = ramp(fam_, n and lv / n >= 2.4)
            palette[4 * p + 1:4 * p + 4] = bytes(ramps[p])
        room["chr"] = bytes(pages["chr"])
        if "upper" in pages:
            room["planet_upper"] = bytes(pages["upper"])
        if "fourth" in pages:
            room["field_fourth" if "field_fourth" in room else "cr_fourth"] = bytes(pages["fourth"])
        room["palette"] = bytes(palette)
        write_attributes(room, quad)
        report.append(dict(room=index, materials={p: "/".join(f"{c:02X}" for c in r) for p, r in ramps.items()},
                           tiles_redrawn=changed))
    return report
