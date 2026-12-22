"""Gradius II restyle of the RC-764 (Nemesis 3) fields, from the MSX character pictures.

Every non-black MSX colour is read as a material (its hue family) and a tone
(dark, mid or light). Each material is drawn on a three-tone Gradius II ramp:
a dark coloured rim where a mass meets the black sky (hair, grass and mesh
strokes keep their MSX tones), the mid tone for the body and the light tone
for the brighter MSX colours and, where a field asks for it, the centre or
the top of each mass. The three background palettes of a field are chosen
among those NES colours so that every 16x16 block keeps the materials it
shows: a palette may hold two hues, as the Gradius II stage palettes do
(10/1A/09, 0C/18/0A, 34/14/0C). Lone star pixels become Gradius II stars (20
and 22). The shapes stay the MSX drawing: no pixel moves. Each MSX character
keeps one NES pattern per palette (the one most of its copies vote for), and
the rarest patterns merge into their nearest neighbours until the field fits
the tile budget it is given.
"""
from itertools import combinations

import numpy as np

from assets import RGB, packed_tile

# TMS9918 colour -> hue family. 1 is black (the sky).
FAMILY = {2: 'green', 3: 'green', 12: 'green', 4: 'blue', 5: 'blue', 6: 'red', 8: 'red', 9: 'red',
          7: 'cyan', 10: 'yellow', 11: 'yellow', 13: 'magenta', 14: 'grey', 15: 'white'}

# Gradius II ramps per family: dark coloured rim, mid body, light
# (art/style_guide.md: 37/26/06, 20/27/16, 10/1A/09, 0C/18/0A, 34/14/04,
# 38/18/08, 20/10/00, 32/22/12, 20/22/02).
RAMP = {
    'red': (0x06, 0x26, 0x37),
    'green': (0x0A, 0x1A, 0x2A),
    'blue': (0x02, 0x12, 0x22),
    'cyan': (0x0C, 0x1C, 0x2C),
    'yellow': (0x08, 0x28, 0x38),
    'magenta': (0x04, 0x24, 0x34),
    'grey': (0x00, 0x10, 0x20),
}
STAR = {7: 0x22, 11: 0x20}
BLACK = 0x0F
TMS_RGB = {2: (0x3E, 0xB8, 0x49), 3: (0x74, 0xD0, 0x7D), 4: (0x59, 0x55, 0xE0), 5: (0x80, 0x76, 0xF1),
           6: (0xB9, 0x5E, 0x51), 7: (0x65, 0xDB, 0xEF), 8: (0xDB, 0x65, 0x59), 9: (0xFF, 0x89, 0x7D),
           10: (0xCC, 0xC3, 0x5E), 11: (0xDE, 0xD0, 0x87), 12: (0x3A, 0xA2, 0x41), 13: (0xB7, 0x66, 0xB5),
           14: (0xCC, 0xCC, 0xCC), 15: (0xFF, 0xFF, 0xFF)}
TMS_LUMA = {c: 0.299 * r + 0.587 * g + 0.114 * b for c, (r, g, b) in TMS_RGB.items()}

# Fields drawn in the Gradius II style; the others keep the direct conversion.
STYLED = (1,)

# Per field: the role (family, tone 1 dark / 2 mid / 3 light) of each MSX
# colour where the default split is wrong, ramp overrides, the share of
# light pixels wanted (lit core), the light direction ('centre' or 'above')
# and a flame corona (MSX colour, family, depth).
FIELD = {
    # Artificial suns (Gradius II stage 1): brown body with dark brown cells,
    # a corona hot near the body (37), orange (27) and dark tips (07).
    1: dict(ramp={'red': (0x07, 0x17, 0x27), 'flame': (0x07, 0x27, 0x37)}, light=0,
            roles={6: ('red', 1), 8: ('red', 2), 9: ('red', 3)}, flame=(9, 'flame', 8)),
}


def _lab(rgb):
    c = np.asarray(rgb, np.float64) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ m.T / np.array([0.9505, 1.0, 1.089])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


LAB = _lab(RGB[:64])
_D = np.sqrt((LAB[:, None, 0] - LAB[None, :, 0]) ** 2
             + 2.5 * ((LAB[:, None, 1] - LAB[None, :, 1]) ** 2 + (LAB[:, None, 2] - LAB[None, :, 2]) ** 2))


def _shift(a, dy, dx, fill):
    p = np.pad(a, 1, constant_values=fill)
    h, w = a.shape
    return p[1 + dy:1 + dy + h, 1 + dx:1 + dx + w]


def _depth(solid, limit=64):
    """4-neighbour distance from each solid pixel to the nearest non-solid one (1 = edge)."""
    d = np.zeros(solid.shape, np.int32)
    cur = solid.copy()
    for k in range(1, limit + 1):
        if not cur.any():
            break
        d[cur] = k
        cur = cur & _shift(cur, -1, 0, False) & _shift(cur, 1, 0, False) & _shift(cur, 0, -1, False) & _shift(cur, 0, 1, False)
    return d


def tones(index, light=0.2, direction='centre', roles=None, flame=None):
    """MSX colour indices (H x W) -> (family name array, tone 1 dark / 2 mid / 3 light, star mask).

    Inside each family the MSX colours split into the mid and the light tone
    at the widest lightness gap. Masses get the dark coloured rim, and the
    middle (or the top) of each mass is lit up to the light share wanted.
    """
    h, w = index.shape
    drawn = index > 1
    around = sum(_shift(drawn, dy, dx, False).astype(np.int32)
                 for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx)
    star = drawn & (around == 0) & np.isin(index, list(STAR))
    solid = drawn & ~star
    fam = np.full(index.shape, '', object)
    tone = np.zeros(index.shape, np.int8)
    for f in set(FAMILY.values()):
        cols = sorted({c for c, g in FAMILY.items() if g == f and np.any(solid & (index == c))},
                      key=lambda c: TMS_LUMA[c])
        for c in cols:
            fam[solid & (index == c)] = f
        if not cols:
            continue
        if len(cols) == 1:
            split = 1
        else:
            gaps = [TMS_LUMA[b] - TMS_LUMA[a] for a, b in zip(cols, cols[1:])]
            split = 1 + int(np.argmax(gaps))
        for i, c in enumerate(cols):
            tone[solid & (index == c)] = 2 if i < split else 3
    for c, (f, t) in (roles or {}).items():
        fam[solid & (index == c)] = f
        tone[solid & (index == c)] = t
    if flame:
        # A corona of one MSX colour around a body: hot inner flame, red tips.
        colour, family, inner = flame
        depth = _depth(solid, inner + 2)
        zone = solid & (index == colour) & (depth <= inner)
        fam[zone] = family
        tone[zone] = np.where(depth[zone] <= 2, 1, np.where(depth[zone] <= inner // 2, 2, 3))
    sky = ~solid
    pu, pd, pl, pr = (_shift(sky, -1, 0, True), _shift(sky, 1, 0, True),
                      _shift(sky, 0, -1, True), _shift(sky, 0, 1, True))
    edge = solid & (pu | pd | pl | pr)
    inner = solid & ~edge
    near = sum(_shift(inner, dy, dx, False).astype(np.int32)
               for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx) > 0
    rim = edge & near
    # Light: the most central (or highest) mid pixels of the masses, up to
    # the wanted share of each family.
    if light:
        depth = _depth(solid, 8).astype(np.float64)
        if direction == 'above':
            run = np.zeros(index.shape, np.float64)
            top = np.zeros(w, np.float64)
            for y in range(h):
                top = np.where(solid[y], top + 1, 0)
                run[y] = top
            score = np.minimum(depth, 4) / 4 + 1.0 / (run + 1)
        else:
            score = np.minimum(depth, 6) / 6
        for f in set(fam[solid].tolist()):
            m = solid & (fam == f)
            n = int(m.sum())
            need = int(light * n) - int((m & (tone == 3)).sum())
            cand = m & (tone == 2) & ~rim & (depth >= 2)
            if need > 0 and cand.any():
                vals = score[cand]
                cut = np.sort(vals)[::-1][min(need, len(vals)) - 1]
                tone[cand & (score >= cut)] = 3
    tone[rim] = 1
    return fam, tone, star


def target_colours(index, stage):
    """NES colour wanted at every pixel, before the 16x16 palette limit."""
    cfg = FIELD.get(stage, {})
    ramps = dict(RAMP, **cfg.get('ramp', {}))
    fam, tone, star = tones(index, cfg.get('light', 0.2), cfg.get('direction', 'centre'), cfg.get('roles'), cfg.get('flame'))
    out = np.full(index.shape, BLACK, np.uint8)
    # White and grey highlights join the hue family that dominates their block.
    h, w = index.shape
    neutral = np.isin(fam, ['white', 'grey'])
    famblock = fam.reshape(h // 16, 16, w // 16, 16).transpose(0, 2, 1, 3).reshape(h // 16, w // 16, 256)
    owner = np.full((h // 16, w // 16), 'grey', object)
    for y in range(h // 16):
        for x in range(w // 16):
            vals = [v for v in famblock[y, x] if v and v not in ('white', 'grey')]
            if vals:
                owner[y, x] = max(set(vals), key=vals.count)
    # ...only where they are a small highlight next to the hue; larger white or
    # grey masses are their own metal material.
    for y in range(h // 16):
        for x in range(w // 16):
            if owner[y, x] == 'grey':
                continue
            vals = famblock[y, x]
            hue = sum(1 for v in vals if v == owner[y, x])
            grey = sum(1 for v in vals if v in ('white', 'grey'))
            if grey * 3 > hue:
                owner[y, x] = 'grey'
    owner_px = np.repeat(np.repeat(owner, 16, 0), 16, 1)
    joined = neutral & (owner_px != 'grey')
    fam = np.where(joined, owner_px, fam)
    tone = np.where(joined & (tone > 1), 3, tone)
    fam = np.where(neutral & ~joined, 'grey', fam)
    for f, ramp in ramps.items():
        for t in (1, 2, 3):
            out[(fam == f) & (tone == t)] = ramp[t - 1]
    for c, v in STAR.items():
        out[star & (index == c)] = v
    return out


def choose_palettes(target, extra=(), count=3, weight=0.5):
    """Three background palettes (light, mid, dark) and the palette of every 16x16 block."""
    h, w = target.shape
    colours = sorted(set(np.unique(target).tolist()) - {BLACK})
    inks = sorted(set(colours) | set(extra)) or [0x20]
    pos = {c: i for i, c in enumerate(colours)}
    blocks = target.reshape(h // 16, 16, w // 16, 16).transpose(0, 2, 1, 3).reshape(-1, 256)
    hist = np.zeros((len(blocks), len(colours)), np.float64)
    for c, i in pos.items():
        hist[:, i] = (blocks == c).sum(1)
    weights = hist ** weight
    pals = list(combinations(inks, min(3, len(inks))))
    loss = np.array([[_D[a, b] for b in inks] for a in colours]).reshape(len(colours), len(inks))
    black = np.array([_D[a, BLACK] + 60 for a in colours])
    under = np.array([np.minimum(loss[:, [inks.index(c) for c in p]].min(1), black) for p in pals])
    cost = weights @ under.T                                   # blocks x palettes
    chosen = [int(np.argmin(cost.sum(0)))]
    while len(chosen) < min(count, len(pals)):
        best = cost[:, chosen].min(1)
        chosen.append(int(np.argmin(np.minimum(best[:, None], cost).sum(0))))
    for _ in range(4):
        for j in range(len(chosen)):
            others = [c for i, c in enumerate(chosen) if i != j]
            base = cost[:, others].min(1) if others else np.full(len(cost), np.inf)
            chosen[j] = int(np.argmin(np.minimum(base[:, None], cost).sum(0)))
    assign = np.argmin(cost[:, chosen], 1).reshape(h // 16, w // 16)
    palettes = []
    for c in chosen:
        p = sorted(pals[c], key=lambda v: -LAB[v, 0])
        palettes.append(tuple(p) + (BLACK,) * (3 - len(p)))
    while len(palettes) < count:
        palettes.append(palettes[-1])
    return palettes, assign


def _fit(keys, budget):
    """Merge the rarest patterns into their nearest neighbours until at most
    `budget` patterns (blank included) remain. The cost of a merge is the
    number of changed pixels times the copies on screen."""
    if budget is None:
        return keys
    counts = {}
    for k in keys.ravel():
        counts[k] = counts.get(k, 0) + 1
    blank = bytes(64)
    names = list(counts)
    if len(names) + (blank not in counts) <= budget:
        return keys
    arr = np.array([np.frombuffer(k, np.uint8) for k in names])
    alive = np.ones(len(names), bool)
    target = {k: k for k in names}
    n = np.array([counts[k] for k in names], np.float64)
    diff = (arr[:, None, :] != arr[None, :, :]).sum(2).astype(np.float64)
    np.fill_diagonal(diff, np.inf)
    total = len(names) + (blank not in counts)
    while total > budget:
        sub = np.where(alive[:, None] & alive[None, :], diff, np.inf)
        cost = sub * n[:, None]
        if blank in target:
            cost[names.index(blank), :] = np.inf
        i, j = np.unravel_index(np.argmin(cost), cost.shape)
        if not np.isfinite(cost[i, j]):
            break
        alive[i] = False
        n[j] += n[i]
        for k, v in target.items():
            if v == names[i]:
                target[k] = names[j]
        total -= 1
    out = np.empty(keys.shape, object)
    for idx in np.ndindex(keys.shape):
        out[idx] = target[keys[idx]]
    return out


def field_background(course, budget=None):
    """Same contract as assets.encode_background for an RC-764 Course. With a
    budget, the field needs at most that many patterns (blank included)."""
    from extract_nemesis3_msx import PAL
    from hud import hud_source
    rgb = np.asarray(course.image.convert('RGB'))
    index = np.zeros(rgb.shape[:2], np.uint8)
    for i, c in enumerate(np.asarray(PAL, np.uint8)):
        index[np.all(rgb == c, axis=2)] = i
    h, w = index.shape
    width = (w + 31) // 32 * 32
    if width != w:
        index = np.pad(index, ((0, 0), (0, width - w)), constant_values=1)
        w = width
    cfg = FIELD.get(course.number, {})
    target = target_colours(index, course.number)
    palettes, assign = choose_palettes(target, cfg.get('extra', ()))
    slot = np.zeros(target.shape, np.uint8)
    pal_px = np.repeat(np.repeat(assign, 16, 0), 16, 1)
    for p, pal in enumerate(palettes):
        inks = [BLACK] + list(pal)
        for c in set(np.unique(target[pal_px == p]).tolist()) - {BLACK}:
            m = (pal_px == p) & (target == c)
            slot[m] = int(np.argmin([_D[c, BLACK] + 60] + [_D[c, v] for v in pal]))
    # One NES pattern per MSX character and palette: the majority of its copies.
    cells = index.reshape(h // 8, 8, w // 8, 8).transpose(0, 2, 1, 3).reshape(h // 8, w // 8, 64)
    tiles = slot.reshape(h // 8, 8, w // 8, 8).transpose(0, 2, 1, 3).reshape(h // 8, w // 8, 64)
    cell_pal = np.repeat(np.repeat(assign, 2, 0), 2, 1)
    votes = {}
    for (y, x) in np.ndindex(cells.shape[:2]):
        key = (cells[y, x].tobytes(), int(cell_pal[y, x]))
        votes.setdefault(key, {}).setdefault(tiles[y, x].tobytes(), 0)
        votes[key][tiles[y, x].tobytes()] += 1
    winner = {k: max(v.items(), key=lambda kv: kv[1])[0] for k, v in votes.items()}
    keys = np.empty(cells.shape[:2], object)
    for (y, x) in np.ndindex(keys.shape):
        keys[y, x] = winner[(cells[y, x].tobytes(), int(cell_pal[y, x]))]
    keys = _fit(keys, budget)
    patterns = {bytes(16): 0}
    grid = np.zeros(cells.shape[:2], np.uint16)
    for (y, x) in np.ndindex(grid.shape):
        value = packed_tile(np.frombuffer(keys[y, x], np.uint8).reshape(8, 8))
        if value not in patterns:
            patterns[value] = len(patterns)
        grid[y, x] = patterns[value]
    ink = bytes(v for pal in palettes for v in (BLACK, *pal)) + hud_source()[1]
    return grid, assign.astype(np.uint8), b''.join(patterns).ljust(4096, b'\0'), ink
