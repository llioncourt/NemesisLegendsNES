"""Restyle the flight terrain of Nemesis and Nemesis 2 in the Gradius II (Famicom) manner.

The rooms arrive here already converted from the MSX maps (tile grid, 16x16
attributes, patterns and palettes chosen by nearest colour). This pass keeps
every tile number, every silhouette (opaque pixel), every 16x16 attribute and
every map record, and redraws the look with the rules measured on Gradius II:

* three tones per palette, the dark slot (3) rims the silhouettes as a
  coloured shadow, not black;
* a palette that holds one material becomes that material's ramp (slot 1
  light, 2 mid, 3 dark) with the light in the centre of the masses;
* a palette that holds two materials keeps both: slot 2 is the body of the
  main material, slot 1 the second material (or the highlight) and slot 3 the
  shared dark rim, so small materials (pipes, lights, grass) keep their hue;
* no dithering, no anti-aliasing.

A tile keeps one drawing wherever it is used: its tones are the majority of
the tones computed for each of its cells on the whole map. Rooms that share a
CHR page (identical pages before this pass) vote together, so they still
share it afterwards.
"""
from collections import Counter, defaultdict
import os
import pickle

import numpy as np

from assets import RGB

ROWS = 22
# Rooms whose terrain this pass redraws; the others keep the nearest-colour
# conversion until their sheet is approved.
TERRAIN_ROOMS = ()
TERRAIN_TILES = 190      # tiles 190/191 carry the burst pair, 192-255 the HUD
GREY = 0
# Material groups on the NES hue wheel: neighbouring hues are one material.
GROUP = {0: 0, 1: 2, 2: 2, 3: 2, 4: 4, 5: 4, 6: 6, 7: 6, 8: 8, 9: 10, 10: 10, 11: 10, 12: 12}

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



def palette_design(hist, levels):
    """Materials of one palette from the families of the pixels it draws.

    Returns (primary, secondary, colours). secondary is None for a palette
    that holds a single material.
    """
    total = hist.sum()
    if not total:
        return GREY, None, RAMPS[GREY]
    grey = hist[GREY]
    hue = hist.copy()
    hue[GREY] = 0
    order = [int(f) for f in np.argsort(-hue, kind="stable") if hue[f] > 0]
    if grey * 2 >= total or not order:
        primary = GREY
        secondary = order[0] if order and hue[order[0]] >= 0.12 * total else None
    else:
        primary = order[0]
        rest = [f for f in order[1:] if hue[f] >= 0.12 * total]
        secondary = rest[0] if rest else (GREY if grey >= 0.12 * total else None)
    lv, n = levels.get(primary, (0, 0))
    bright = bool(n) and lv / n >= 2.4
    light, mid, dark = ramp(primary, bright)
    if secondary is None:
        return primary, None, (light, mid, dark)
    # Two materials: the second keeps its own hue in slot 1.
    lv2, n2 = levels.get(secondary, (0, 0))
    if secondary == GREY:
        second = 0x20 if not n2 or lv2 / n2 >= 1.5 else 0x10
    else:
        second = (0x20 if not n2 or lv2 / n2 >= 1.5 else 0x10) + secondary
    return primary, secondary, (second, mid, dark)


def hue_distance(a, b):
    if a == b:
        return 0
    if a == GREY or b == GREY:
        return 6
    d = abs(a - b) % 12
    return min(d, 12 - d)


def tone_map(codes, slots, kinds):
    """Gradius II tones (0 backdrop, 1 light, 2 mid, 3 dark) for every pixel.

    kinds[y, x] is (primary, secondary) of the palette of each 8x8 cell; a
    secondary of -1 marks a single-material palette.
    """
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
    fam = np.array([family(c) for c in range(64)])[codes]
    tones = np.where(opaque, 2, 0).astype(np.uint8)
    h, w = codes.shape
    for y in range(0, h, 8):
        for x in range(0, w, 8):
            sl = (slice(y, y + 8), slice(x, x + 8))
            o = opaque[sl]
            if not o.any():
                continue
            primary, secondary = kinds[y // 8, x // 8]
            cell = tones[sl]
            l = luma[sl]
            if secondary >= 0:
                f = fam[sl]
                second = np.zeros((8, 8), bool)
                for v in np.unique(f[o]):
                    if hue_distance(int(v), secondary) < hue_distance(int(v), primary):
                        second |= f == v
                cell[o & second] = 1
                inks = np.unique(l[o & ~second])
                if len(inks) >= 3:
                    cell[o & ~second & (l == inks[0])] = 3
                continue
            inks, counts = np.unique(l[o], return_counts=True)
            if len(inks) >= 3:
                cell[o & (l == inks[0])] = 3
            if len(inks) >= 2 and counts[-1] <= 0.6 * o.sum():
                cell[o & (l == inks[-1])] = 1
            else:
                bright = o & (l == inks[-1])
                cell[bright & (top_lit[sl] | (dist[sl] >= 3) & (len(inks) >= 2))] = 1
    tones[rim] = 3
    return tones


def darken(code):
    """The Gradius II rim colour of an ink: the same hue at the darkest level."""
    code &= 63
    hue = code & 15
    if hue in (0, 13, 14, 15):
        return 0x00
    return hue


def deepen(code):
    """Pastel MSX inks become the saturated level; whites stay white."""
    code &= 63
    hue = code & 15
    if code >= 0x30:
        return 0x20 if hue in (0, 13, 14, 15) or family(code) == GREY else 0x20 + hue
    return code


def rim_tones(slots, darkest):
    """Old slots with the thick silhouettes rimmed in each cell's dark slot."""
    opaque = slots != 0
    dist = distance_to_backdrop(opaque)
    interior = dist >= 2
    near = interior.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            near |= shift(interior, dy, dx, False)
    rim = (dist == 1) & near
    return np.where(rim, darkest, slots).astype(np.uint8)


def restyle_rooms(rooms, protected=None, enabled=None):
    """Outline and deepen the terrain of the enabled rooms (0-27).

    Every palette keeps its slots and its materials: the darkest slot becomes
    the dark of its hue and rims the silhouettes, pastel MSX inks take the
    saturated level. A tile keeps one drawing wherever it is used (majority
    of its cells); rooms that share CHR pages vote together.
    """
    dump = os.environ.get("NL_G2_DUMP")
    if dump:
        with open(dump, "wb") as f:
            pickle.dump(rooms[:28], f)
    protected = protected or {}
    enabled = range(28) if enabled is None else enabled
    votes = defaultdict(lambda: np.zeros((8, 8, 4), np.int64))
    plans = []
    for index in enabled:
        room = rooms[index]
        sheet = Sheet(room)
        tiles, pal = decode(room)
        codes, slots = render_codes(room, sheet, tiles, pal)
        keep = set(protected.get(index, ()))
        h, w = tiles.shape
        palette = np.frombuffer(room["palette"], np.uint8)
        dark_slot = {}
        for p in range(3):
            colours = [int(palette[4 * p + k]) & 63 for k in (1, 2, 3)]
            dark_slot[p] = 1 + int(np.argmin([LUMA[c] for c in colours]))
        darkest = np.zeros(slots.shape, np.uint8)
        for y in range(h):
            for x in range(w):
                darkest[8 * y:8 * y + 8, 8 * x:8 * x + 8] = dark_slot[int(pal[y, x])]
        tones = rim_tones(slots, darkest)
        fam = np.array([GROUP[family(c)] for c in range(64)])
        level = np.array([c >> 4 for c in range(64)])
        cellpal = np.repeat(np.repeat(pal, 8, axis=0), 8, axis=1)
        # One ramp per material group in the room, on its most used hue.
        seen = codes[slots != 0]
        rep = {}
        for g in set(GROUP.values()):
            hues = [family(c) for c in seen if GROUP[family(c)] == g]
            if hues:
                rep[g] = Counter(hues).most_common(1)[0][0]
        colours = {}
        for p in range(3):
            if p in keep:
                continue
            mask = (slots != 0) & (cellpal == p)
            drawn = codes[mask]
            old = [int(palette[4 * p + k]) & 63 for k in (1, 2, 3)]
            rank = np.argsort([LUMA[c] for c in old], kind="stable")   # dark, mid, light
            hist = np.bincount(fam[drawn], minlength=13)
            hue = hist.copy()
            hue[GREY] = 0
            grey_major = hist[GREY] * 2 >= hist.sum() or not hue.any()
            primary = GREY if grey_major else int(hue.argmax())
            # Single material when every other group is a speck (stars).
            others = hist.sum() - hist[primary] - (0 if primary == GREY else hist[GREY])
            single = others < 24
            out = [0, 0, 0]
            if single:
                f_ = rep.get(primary, primary) if primary != GREY else GREY
                sel = fam[drawn] == primary
                bright = sel.any() and level[drawn][sel].mean() >= 2.4
                light, mid, dark = ramp(f_, bright)
                for role, slot_ in zip((dark, mid, light), rank):
                    out[slot_] = role
            else:
                # The darkest ink keeps its hue as the rim (white and blue metal
                # takes a dark blue rim, as the Gradius II craft do).
                darkest_ink = old[rank[0]]
                dark = darken(darkest_ink) if family(darkest_ink) != GREY else 0x00
                for k_, slot_ in enumerate(rank):
                    out[slot_] = dark if k_ == 0 else deepen(old[slot_])
            colours[p] = out
        cells = defaultdict(list)
        for x in range(w):
            for y in range(h):
                if int(pal[y, x]) in keep:
                    continue
                for k in sheet.keys(int(tiles[y, x]), x):
                    cells[k].append((y, x))
        for k, where in cells.items():
            acc = votes[unit(sheet, k)]
            for y, x in where:
                block = tones[y * 8:y * 8 + 8, x * 8:x * 8 + 8]
                np.add.at(acc, (np.arange(8)[:, None], np.arange(8)[None, :], block), 1)
        plans.append(dict(index=index, room=room, sheet=sheet, cells=cells, keep=keep, dark_slot=dark_slot,
                          colours=colours))
    report = []
    for plan in plans:
        room, sheet = plan["room"], plan["sheet"]
        pages = {name: bytearray(sheet.data(name)) for name in ("chr", "upper", "fourth")
                 if sheet.data(name) is not None}
        changed = 0
        for k in plan["cells"]:
            name, i = k
            acc = votes[unit(sheet, k)]
            old = pixels(sheet.pattern(k))
            if acc[:, :, 1:].sum() == 0:
                continue
            new = np.where(old != 0, acc[:, :, 1:].argmax(axis=2) + 1, 0).astype(np.uint8)
            if not np.array_equal(new, old):
                pages[name][16 * i:16 * i + 16] = pattern(new)
                changed += 1
        palette = bytearray(room["palette"])
        for p, colours in plan["colours"].items():
            palette[4 * p + 1:4 * p + 4] = bytes(colours)
        room["chr"] = bytes(pages["chr"])
        if "upper" in pages:
            room["planet_upper"] = bytes(pages["upper"])
        if "fourth" in pages:
            room["field_fourth" if "field_fourth" in room else "cr_fourth"] = bytes(pages["fourth"])
        room["palette"] = bytes(palette)
        report.append(dict(room=plan["index"], palettes=room["palette"][:12].hex("/"), tiles_redrawn=changed))
    return report
