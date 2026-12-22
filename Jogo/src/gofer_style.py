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
# light pixels wanted (lit core), the light direction ('centre' or 'above'),
# a flame corona (MSX colour, family, depth), the weight exponent of the
# palette choice (lower keeps small materials), the number of palettes and a
# tile cap.
FIELD = {
    # Artificial suns (Gradius II stage 1 inks 37/27/16): orange body with
    # red swirls, a peach highlight dithered into the centre (light from the
    # upper left), and a flame corona hot near the body with red tips.
    1: dict(ramp={'red': (0x16, 0x27, 0x37), 'flame': (0x16, 0x27, 0x37)}, light=0.22, dither=0.08,
            roles={6: ('red', 1), 8: ('red', 2), 9: ('red', 2)}, flame=(9, 'flame', 8)),
    # Jungle: green foliage with a dark green rim (0A/1A/2A), salmon buds,
    # red vine net, pink and magenta flower. A low weight keeps the buds.
    2: dict(ramp={'green': (0x0A, 0x1A, 0x2A), 'red': (0x06, 0x16, 0x26), 'yellow': (0x18, 0x28, 0x38)},
            weight=0.3,
            roles={12: ('green', 2), 2: ('green', 3), 3: ('green', 3), 6: ('red', 1), 8: ('red', 2),
                   9: ('red', 3), 10: ('yellow', 2), 11: ('yellow', 3)}),
    # Blue waves and streaks (Gradius II blues 22/12/02).
    3: dict(ramp={'blue': (0x02, 0x12, 0x22)}, roles={4: ('blue', 2), 5: ('blue', 3)}),
    # Space debris: white and grey metal, yellow and blue parts.
    5: dict(weight=0.3),
    # Flesh grass and cell mesh (Gradius II stage 7 inks 36/26/16).
    6: dict(ramp={'red': (0x16, 0x26, 0x36)}, roles={6: ('red', 1), 8: ('red', 2), 9: ('red', 3)}),
    # Grey rock columns lit from above with a dark red rim (Gradius II
    # stage 2 inks 20/10/06), orange floor, red and blue streaks.
    7: dict(ramp={'yellow': (0x17, 0x27, 0x37), 'grey': (0x06, 0x10, 0x20), 'red': (0x06, 0x16, 0x26)},
            weight=0.5, light=0.35, direction='above'),
    # Blue machine corridor with cyan lamps and a magenta organism.
    8: dict(weight=0.3),
    # Green maze with a dark green rim, blue walkways.
    9: dict(ramp={'green': (0x0A, 0x1A, 0x2A)}, weight=0.3,
            roles={12: ('green', 2), 2: ('green', 3), 3: ('green', 3)}),
    # Fortress: grey metal plates with blue panels (Gradius II stage 6).
    # Two palettes and 60 tiles keep it under 256 distinct 4x4 blocks.
    10: dict(weight=0.5, palettes=2, tiles=60),
    # Last base: red organism, blue and white machinery.
    11: dict(weight=0.3),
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
    """4-neighbour distance from each solid pixel to the nearest non-solid one
    (1 = edge). The picture border is not an edge: a mass cut by the top or
    bottom of the field keeps the depths of its whole copies."""
    d = np.zeros(solid.shape, np.int32)
    cur = solid.copy()
    for k in range(1, limit + 1):
        if not cur.any():
            break
        d[cur] = k
        cur = cur & _shift(cur, -1, 0, True) & _shift(cur, 1, 0, True) & _shift(cur, 0, -1, True) & _shift(cur, 0, 1, True)
    return d


def _components(mask):
    """8-connected labels of a boolean picture: union-find over the horizontal runs."""
    h, w = mask.shape
    lab = np.zeros((h, w), np.int32)
    parent = [0]

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    previous = []
    for y in range(h):
        edges = np.flatnonzero(np.diff(np.concatenate(([0], mask[y].astype(np.int8), [0]))))
        runs = []
        j = 0
        for s, e in zip(edges[::2].tolist(), edges[1::2].tolist()):
            n = len(parent)
            parent.append(n)
            # runs of the row above that touch [s-1, e] (8-connected)
            while j < len(previous) and previous[j][1] < s:
                j += 1
            k = j
            while k < len(previous) and previous[k][0] <= e:
                ra, rb = find(n), find(previous[k][2])
                if ra != rb:
                    parent[max(ra, rb)] = min(ra, rb)
                k += 1
            runs.append((s, e, n))
            lab[y, s:e] = n
        previous = runs
    roots = np.array([find(i) for i in range(len(parent))], np.int32)
    return roots[lab]


def _radial(solid):
    """Closeness of each solid pixel to the centre of its mass, lit a little
    from the upper left (1 at the hot spot, 0 at the far edge). The centre
    comes from the bounding box, so a mass cut by the top or bottom of the
    field keeps the geometry of its whole copies."""
    h, w = solid.shape
    lab = _components(solid)
    score = np.zeros(solid.shape, np.float64)
    ys, xs = np.nonzero(solid)
    ids = lab[ys, xs]
    n = ids.max() + 1
    y0 = np.full(n, h); y1 = np.full(n, -1); x0 = np.full(n, w); x1 = np.full(n, -1)
    np.minimum.at(y0, ids, ys); np.maximum.at(y1, ids, ys)
    np.minimum.at(x0, ids, xs); np.maximum.at(x1, ids, xs)
    rx = (x1 - x0 + 1) / 2.0
    ry = (y1 - y0 + 1) / 2.0
    cx = (x0 + x1) / 2.0
    cy = (y0 + y1) / 2.0
    top = (y0 == 0) & (ry < rx)
    bottom = (y1 == h - 1) & (ry < rx)
    cy = np.where(top, y1 - rx + 0.5, np.where(bottom, y0 + rx - 0.5, cy))
    r = np.maximum(rx, np.where(top | bottom, rx, ry))
    hy, hx = cy[ids] - 0.2 * r[ids], cx[ids] - 0.2 * r[ids]
    d = np.hypot(ys - hy, xs - hx)
    score[ys, xs] = 1 - d / np.maximum(1.2 * r[ids], 1)
    return score


def tones(index, light=0.2, direction='centre', roles=None, flame=None, dither=0, holes=0):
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
    if holes:
        # Small black holes inside a mass (pupils, cracks) are drawn detail,
        # not sky: the light around them is not turned into a rim.
        lab = _components(sky)
        size = np.bincount(lab.ravel())
        border = np.unique(np.concatenate((lab[0], lab[-1])))
        small = (size[lab] <= holes) & ~np.isin(lab, border)
        sky = sky & ~small
    pu, pd, pl, pr = (_shift(sky, -1, 0, False), _shift(sky, 1, 0, False),
                      _shift(sky, 0, -1, False), _shift(sky, 0, 1, False))
    edge = solid & (pu | pd | pl | pr)
    inner = solid & ~edge
    near = sum(_shift(inner, dy, dx, False).astype(np.int32)
               for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx) > 0
    rim = edge & near
    # Light: the most central (or highest) mid pixels of the masses, up to
    # the wanted share of each family.
    # The light state of each 8x8 cell: 0 none, 1 dithered edge, 2 lit.
    state = np.zeros(index.shape, np.uint8)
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
            # Centre light is decided per character cell, so every copy of an
            # MSX character is either lit or not and keeps one NES pattern.
            score = _radial(solid)
            cells = score.reshape(h // 8, 8, w // 8, 8)
            mass = solid.reshape(h // 8, 8, w // 8, 8).sum((1, 3))
            mean = cells.sum((1, 3)) / np.maximum(mass, 1)
            score = np.where(solid, np.repeat(np.repeat(mean, 8, 0), 8, 1), 0)
        yy, xx = np.indices(index.shape)
        for f in set(fam[solid].tolist()):
            m = solid & (fam == f)
            n = int(m.sum())
            need = int(light * n) - int((m & (tone == 3)).sum())
            cand = m & (tone == 2) & ~rim & (depth >= 2)
            if need > 0 and cand.any():
                vals = score[cand]
                cut = np.sort(vals)[::-1][min(need, len(vals)) - 1]
                lit = cand & (score >= cut)
                tone[lit] = 3
                state[m & (score >= cut)] = 2
                if dither:
                    # a checkerboard band softens the edge of the highlight
                    ring = m & (score < cut) & (score >= cut - dither)
                    tone[cand & ring & ((yy + xx) % 2 == 0)] = 3
                    state[ring] = 1
    tone[rim] = 1
    return fam, tone, star, state


def target_colours(index, stage):
    """NES colour wanted at every pixel, before the 16x16 palette limit."""
    cfg = FIELD.get(stage, {})
    ramps = dict(RAMP, **cfg.get('ramp', {}))
    fam, tone, star, state = tones(index, cfg.get('light', 0), cfg.get('direction', 'centre'), cfg.get('roles'),
                                   cfg.get('flame'), cfg.get('dither', 0), cfg.get('holes', 0))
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
    return out, state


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
    while len(palettes) < 3:
        palettes.append(palettes[-1])
    return palettes, assign


def _fit(keys, budget):
    """Merge the rarest patterns into their nearest neighbours until at most
    `budget` patterns (blank included) remain. The cost of a merge is the
    weighted number of changed pixels times the copies on screen."""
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
    # Changing a tone inside a shape is cheap; moving its outline (a drawn
    # pixel lost to the sky or a pixel added to it) costs eight times more.
    shape = arr > 0
    tone = ((arr[:, None, :] != arr[None, :, :]) & shape[:, None, :] & shape[None, :, :]).sum(2)
    outline = (shape[:, None, :] != shape[None, :, :]).sum(2)
    diff = (tone + 8 * outline).astype(np.float64)
    np.fill_diagonal(diff, np.inf)
    total = len(names) + (blank not in counts)
    while total > budget:
        sub = np.where(alive[:, None] & alive[None, :], diff, np.inf)
        cost = sub * n[:, None]
        if blank in target:
            # the blank tile never changes into another one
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
    from hud import panel_palette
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
    target, state = target_colours(index, course.number)
    palettes, assign = choose_palettes(target, cfg.get('extra', ()), count=cfg.get('palettes', 3),
                                       weight=cfg.get('weight', 0.5))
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
    cell_light = state.reshape(h // 8, 8, w // 8, 8).max((1, 3))
    votes = {}
    for (y, x) in np.ndindex(cells.shape[:2]):
        key = (cells[y, x].tobytes(), int(cell_pal[y, x]), int(cell_light[y, x]))
        votes.setdefault(key, {}).setdefault(tiles[y, x].tobytes(), 0)
        votes[key][tiles[y, x].tobytes()] += 1
    winner = {k: max(v.items(), key=lambda kv: kv[1])[0] for k, v in votes.items()}
    keys = np.empty(cells.shape[:2], object)
    for (y, x) in np.ndindex(keys.shape):
        keys[y, x] = winner[(cells[y, x].tobytes(), int(cell_pal[y, x]), int(cell_light[y, x]))]
    if 'tiles' in cfg:
        budget = min(budget or cfg['tiles'], cfg['tiles'])
    keys = _fit(keys, budget)
    patterns = {bytes(16): 0}
    grid = np.zeros(cells.shape[:2], np.uint16)
    for (y, x) in np.ndindex(grid.shape):
        value = packed_tile(np.frombuffer(keys[y, x], np.uint8).reshape(8, 8))
        if value not in patterns:
            patterns[value] = len(patterns)
        grid[y, x] = patterns[value]
    ink = bytes(v for pal in palettes for v in (BLACK, *pal)) + panel_palette()
    return grid, assign.astype(np.uint8), b''.join(patterns).ljust(4096, b'\0'), ink


# --------------------------------------------------------------------------
# Sprites: the MSX enemy layers (one colour each) become one Gradius II
# sprite of three tones in one of the chapter's sprite palettes, which are
# the Gradius II ones (20/22/02, 20/27/16, 20/12/26, 38/18/08).

def msx_pose(layers, sprgen):
    """MSX colour picture of a pose: layers [(x, y, pattern, colour)], the
    first on top. Returns (picture, x0, y0)."""
    x0 = min(x for x, _, _, _ in layers)
    y0 = min(y for _, y, _, _ in layers)
    w = max(x for x, _, _, _ in layers) - x0 + 16
    h = max(y for _, y, _, _ in layers) - y0 + 16
    pic = np.zeros((h, w), np.uint8)
    for x, y, p, colour in reversed(layers):
        raw = sprgen[8 * p:8 * p + 32]
        bits = np.unpackbits(np.frombuffer(bytes(raw), np.uint8)).reshape(2, 16, 8)
        mask = np.concatenate((bits[0], bits[1]), axis=1).astype(bool)
        if colour & 15:
            pic[y - y0:y - y0 + 16, x - x0:x - x0 + 16][mask] = colour & 15
    return pic, x0, y0


def sprite_tones(pic, light=0.23):
    """Gradius II tones of a sprite: 3 dark coloured rim and MSX holes, 1 light
    for the brighter colour layers and the centre of the mass, 2 mid."""
    solid = pic > 0
    h, w = pic.shape
    # small enclosed holes are drawn detail: they become dark
    outside = ~solid
    reach = np.zeros_like(outside)
    reach[0, :] |= outside[0, :]; reach[-1, :] |= outside[-1, :]
    reach[:, 0] |= outside[:, 0]; reach[:, -1] |= outside[:, -1]
    while True:
        grown = reach | (outside & (_shift(reach, -1, 0, False) | _shift(reach, 1, 0, False)
                                    | _shift(reach, 0, -1, False) | _shift(reach, 0, 1, False)))
        if (grown == reach).all():
            break
        reach = grown
    holes = outside & ~reach
    tone = np.where(solid, 2, 0).astype(np.uint8)
    cols = [c for c in np.unique(pic[solid]).tolist()]
    if len(cols) > 1:
        base = max(cols, key=lambda c: int((pic == c).sum()))
        for c in cols:
            if c == base:
                continue
            if TMS_LUMA[c] > TMS_LUMA[base] + 25:
                tone[pic == c] = 1
            elif TMS_LUMA[c] < TMS_LUMA[base] - 25:
                tone[pic == c] = 3
    body = solid | holes
    tone[holes] = 3
    sky = ~body
    pu, pd, pl, pr = (_shift(sky, -1, 0, True), _shift(sky, 1, 0, True),
                      _shift(sky, 0, -1, True), _shift(sky, 0, 1, True))
    edge = solid & (pu | pd | pl | pr)
    thin = solid & ((pu & pd) | (pl & pr))
    tone[edge & ~thin] = 3
    # light: the most central mid pixels, lit from the upper left
    if light:
        depth = _depth(body, 16).astype(np.float64)
        ys, xs = np.nonzero(solid)
        cy, cx = ys.mean() - 0.15 * h, xs.mean() - 0.15 * w
        yy, xx = np.indices(pic.shape)
        score = depth - 0.15 * np.hypot(yy - cy, xx - cx)
        cand = (tone == 2) & ~edge
        need = int(light * solid.sum()) - int((tone == 1).sum())
        if need > 0 and cand.any():
            cut = np.sort(score[cand])[::-1][min(need, int(cand.sum())) - 1]
            tone[cand & (score >= cut)] = 1
    return tone


def sprite_palette(pic, palettes):
    """Index of the sprite palette for a pose: the Gradius II class rule (blue,
    cyan, white, grey and green to the blue ramp, red and yellow to the red
    one, magenta to the two-hue one), by the hue of the main MSX colour."""
    solid = pic > 0
    main = int(np.bincount(pic[solid], minlength=16)[1:].argmax()) + 1
    fam = FAMILY.get(main, 'grey')
    want = {'blue': 0x22, 'cyan': 0x22, 'white': 0x22, 'grey': 0x22, 'green': 0x22,
            'red': 0x27, 'yellow': 0x27, 'magenta': 0x12}[fam]
    return min(range(len(palettes)), key=lambda i: min(_D[want, v] for v in palettes[i]))


def sprite_slots(tone, palette):
    """Palette slot (1-3) of each tone: light, mid and dark by lightness."""
    order = sorted((1, 2, 3), key=lambda s: -LAB[palette[s - 1], 0])
    out = np.zeros(tone.shape, np.uint8)
    for t, s in zip((1, 2, 3), order):
        out[tone == t] = s
    return out
