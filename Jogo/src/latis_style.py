"""Gradius II (Famicom) art standard for the Salamander chapter (RC-758).

Every picture is still drawn from the bytes of the MSX cartridge: the same
characters at the same places. This module only inks them the way the
Famicom Gradius II draws (art direction of 28/10, kept on the VRC7 line on
22/12), one field at a time, and only where the result beats the direct
conversion of the MSX colours that the fields had up to CP0031:

* each material keeps its own ramp of three tones (light, mid, dark), and
  several materials can share an attribute palette, as in the Gradius II
  stages, so small lamps, ducts and vents keep their colour;
* the light sits in the middle of each mass and the rim of every mass is the
  dark of its own material, not black;
* the black cracks of the MSX drawing stay where they carry texture (they
  can take the dark of the material instead, field by field);
* no anti-aliasing and no dithering are added;
* stars keep their dots on the palette of the playfield HUD.

Each MSX character gets one inked pattern, voted over all its appearances,
so the rim never depends on a neighbour that changes across the map.
"""
from collections import Counter

import numpy as np

# Material of each TMS9918 colour (0 transparent and 1 black have none).
GROUP = {2: 'green', 3: 'green', 12: 'green', 4: 'blue', 5: 'blue', 7: 'cyan', 6: 'red', 8: 'red', 9: 'red',
         13: 'magenta', 10: 'yellow', 11: 'yellow', 14: 'white', 15: 'white'}
GROUPS = ('red', 'yellow', 'green', 'cyan', 'blue', 'magenta', 'white')
# Closest legal NES colour of each TMS9918 colour, for colours a field does not ink.
NEAREST = {2: 0x2B, 3: 0x2B, 4: 0x12, 5: 0x22, 6: 0x16, 7: 0x2C, 8: 0x26, 9: 0x26, 10: 0x27, 11: 0x38,
           12: 0x1B, 13: 0x25, 14: 0x10, 15: 0x20}


def shift(a, dy, dx, fill):
    out = np.full_like(a, fill)
    h, w = a.shape
    out[max(dy, 0):h + min(dy, 0), max(dx, 0):w + min(dx, 0)] = a[max(-dy, 0):h + min(-dy, 0), max(-dx, 0):w + min(-dx, 0)]
    return out


def erode(mask, fill=True):
    out = mask.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy or dx:
                out &= shift(mask, dy, dx, fill)
    return out


def dilate(mask):
    out = mask.copy()
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            if dy or dx:
                out |= shift(mask, dy, dx, False)
    return out


def near4(mask):
    return shift(mask, 1, 0, False) | shift(mask, -1, 0, False) | shift(mask, 0, 1, False) | shift(mask, 0, -1, False)


def structure(col):
    """Masses of an MSX colour picture: (space, crack, edge, thin)."""
    black = col <= 1
    # Space is black at least three pixels wide; narrower black is a crack.
    space = dilate(erode(black))
    crack = black & ~space
    solid = ~space
    edge = solid & near4(space)
    core = erode(solid)
    thin = edge & ~dilate(core)
    return space, crack, edge, thin


def pack(tile):
    """8x8 indices 0..3 -> 16 bytes of NES 2bpp planes."""
    bits = 1 << np.arange(7, -1, -1)
    lo = ((tile & 1) * bits).sum(axis=1).astype(np.uint8)
    hi = (((tile >> 1) & 1) * bits).sum(axis=1).astype(np.uint8)
    return lo.tobytes() + hi.tobytes()


def vote(cells, picture):
    """cells: {content: [(row, column), ...]} on the 8x8 cells of picture.
    Returns one 8x8 pattern per content: the most frequent over its places."""
    chosen = {}
    for content, where in cells.items():
        seen = Counter(picture[y * 8:y * 8 + 8, x * 8:x * 8 + 8].tobytes() for y, x in where)
        best = max(seen.items(), key=lambda kv: (kv[1], kv[0]))[0]
        chosen[content] = np.frombuffer(best, picture.dtype).reshape(8, 8)
    return chosen


def star_pattern(content):
    """A star character (at most six ink pixels in a 3x3 box) keeps its dots on
    the panel palette (hud.PANEL_PALETTE 0F 20 27 22): white and cyan slot 1
    (20), yellow and red slot 2 (27), blue slot 3 (22), as the Gradius II star
    field mixes white, blue and orange dots. Returns None for any other
    character."""
    px = np.frombuffer(content, np.uint8).reshape(8, 8)
    ys, xs = np.nonzero(px > 1)
    if not 0 < len(ys) <= 6 or ys.max() - ys.min() > 2 or xs.max() - xs.min() > 2:
        return None
    slot = {'blue': 3, 'white': 1, 'cyan': 1, 'green': 1, 'yellow': 2, 'red': 2, 'magenta': 2}
    out = np.zeros((8, 8), np.uint8)
    for y, x in zip(ys, xs):
        out[y, x] = slot[GROUP[int(px[y, x])]]
    return out


def box_sum(mask, r):
    """Number of set pixels in the (2r+1)x(2r+1) window around every pixel."""
    a = np.pad(mask.astype(np.int32), r)
    c = a.cumsum(0).cumsum(1)
    c = np.pad(c, ((1, 0), (1, 0)))
    n = 2 * r + 1
    return c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]


def material(col, default):
    """Colour group index of every pixel: its own for ink, the most frequent
    one within two pixels for the black cracks and rims around it."""
    ink = col > 1
    gidx = np.full(col.shape, GROUPS.index(default), np.int8)
    counts = np.stack([box_sum(ink & np.isin(col, [c for c, g in GROUP.items() if g == name]), 2) for name in GROUPS])
    near = counts.argmax(axis=0).astype(np.int8)
    some = counts.max(axis=0) > 0
    gidx[some] = near[some]
    for c, g in GROUP.items():
        gidx[col == c] = GROUPS.index(g)
    return gidx


def depth(mask):
    """4-neighbour distance of every set pixel to the nearest clear pixel
    (outside the picture counts as set, so the map border makes no rim)."""
    d = np.zeros(mask.shape, np.uint8)
    cur = mask.copy()
    k = 0
    while cur.any() and k < 8:
        k += 1
        d[cur] = k
        cur = cur & shift(cur, 1, 0, True) & shift(cur, -1, 0, True) & shift(cur, 0, 1, True) & shift(cur, 0, -1, True)
    return d


def ink_field(col, config):
    """MSX colour picture -> NES colour picture in the Gradius II way: each MSX
    colour takes its place in the three-tone ramp of its material, the black
    cracks inside a mass and the rim of every mass take the dark of the
    material around them, space stays black (0F)."""
    space, crack, edge, thin = structure(col)
    groups = material(col, config['main'])
    out = np.full(col.shape, 0x0F, np.uint8)
    for c, nes in {**NEAREST, **config['ink']}.items():
        out[col == c] = nes
    bands = config.get('bands')
    if bands:
        # Gradius II draws solid tone bands where the MSX dithers two colours:
        # a pixel of the pair takes the light only where the lighter colour
        # holds the majority of its 3x3 neighbourhood, the body elsewhere.
        pair = np.isin(col, (bands['body_colour'], bands['light_colour']))
        lit = box_sum(col == bands["light_colour"], 1) >= bands.get("share", 5)
        out[pair] = bands['body']
        out[pair & lit] = bands['light']
    dark = np.array([config['dark'].get(g, config['dark'][config['main']]) for g in GROUPS], np.uint8)
    if config.get('cracks', True):
        out[crack] = dark[groups[crack]]
    lit = config.get('lit')
    if lit:
        # Light on the crest of each fold: a body pixel between two darker
        # strokes (one within 'reach' above, one within 'reach' below) that
        # touches neither takes the light of the ramp. Flat areas stay mid.
        stroke = np.isin(col, lit['strokes'])
        reach = lit['reach']
        above = np.zeros_like(stroke)
        below = np.zeros_like(stroke)
        for k in range(1, reach + 1):
            above |= shift(stroke, k, 0, False)
            below |= shift(stroke, -k, 0, False)
        crest = (col == lit['colour']) & above & below & ~near4(stroke)
        out[crest] = lit['light']
    rimmed = config.get('rim', GROUPS)
    rim = edge & ~thin & np.isin(groups, [GROUPS.index(g) for g in rimmed])
    if config.get('ink_rim'):
        # Only drawn pixels take the rim: a black notch at the edge of a mass
        # stays black instead of sticking out as a dark mark.
        rim &= col > 1
    out[rim] = dark[groups[rim]]
    out[space] = 0x0F
    return out


def colour_error(a, b):
    """Weighted RGB distance between NES colours (the encode_background metric)."""
    from assets import RGB
    d = RGB[np.asarray(a)].astype(np.int32)[..., None, :] - RGB[np.asarray(b)].astype(np.int32)[None, ...]
    return (d ** 2 * (3, 5, 2)).sum(axis=-1)


def fit_palettes(hist, colours, count=3, rounds=3, fixed=()):
    """Palettes of up to three colours for blocks whose colour histograms are
    hist (blocks x colours): greedy choice, then coordinate refinement. Every
    colour can also fall back to the black of slot 0. fixed palettes are kept
    and the rest are fitted around them."""
    from itertools import combinations
    k = len(colours)
    cand = [c for n in range(min(3, k), 0, -1) for c in combinations(range(k), n)]
    for p in fixed:
        key = tuple(sorted(colours.index(c) for c in p if c in colours))
        if key and key not in cand:
            cand.append(key)
    err = colour_error(colours, list(colours) + [0x0F])  # k x (k+1)
    cost = np.array([[min(err[i, j] for j in (*p, k)) for i in range(k)] for p in cand], np.int64)
    blocks = hist.astype(np.int64) @ cost.T  # blocks x candidates
    chosen = [cand.index(tuple(sorted(colours.index(c) for c in p if c in colours))) for p in fixed]
    free = list(range(len(chosen), count))
    for _ in free:
        best = blocks[:, chosen].min(axis=1) if chosen else None
        total = (np.minimum(best[:, None], blocks) if chosen else blocks).sum(axis=0)
        chosen.append(int(total.argmin()))
    for _ in range(rounds):
        for i in free:
            others = [c for j, c in enumerate(chosen) if j != i]
            best = blocks[:, others].min(axis=1)
            chosen[i] = int(np.minimum(best[:, None], blocks).sum(axis=0).argmin())
    return [tuple(colours[j] for j in cand[c]) for c in chosen]


def luminance(c):
    from assets import RGB
    return float((RGB[c] * (0.299, 0.587, 0.114)).sum())


def background_art(col, cells, config, hud):
    """Gradius II background from an MSX colour picture.

    col: MSX colour indices, (8*rows, 8*columns); cells: {64-byte MSX
    character pixels: [(row, column), ...]}. Returns (grid, attributes,
    sheet, palette) in the layout of assets.encode_background: tile 0 is the
    blank tile, attributes hold one palette per 16x16 block, palettes 0-2 are
    the field's own (config['palettes']) or fitted to the inked field, and
    several materials can share one, as in the Gradius II stages; palette 3
    is the HUD palette, also used by the stars."""
    inked = ink_field(col, config)
    stars = {content: star_pattern(content) for content in cells}
    chosen = vote({c: w for c, w in cells.items() if stars[c] is None}, inked)
    hud_colours = np.array([0x0F, *hud[1:4]], np.uint8)
    for content, star in stars.items():
        if star is not None:
            chosen[content] = hud_colours[star]
    h, w = col.shape[0] // 8, col.shape[1] // 8
    picture = np.full(col.shape, 0x0F, np.uint8)
    starry = np.zeros((h, w), bool)
    for content, where in cells.items():
        for y, x in where:
            picture[y * 8:y * 8 + 8, x * 8:x * 8 + 8] = chosen[content]
            starry[y, x] = stars[content] is not None
    ground = (picture != 0x0F).reshape(h, 8, w, 8).any(axis=(1, 3)) & ~starry
    # Palettes are fitted to the terrain only; space and star blocks take the HUD palette.
    blocks = picture.reshape(h // 2, 16, w // 2, 16).transpose(0, 2, 1, 3).reshape(-1, 256)
    land = ground.reshape(h // 2, 2, w // 2, 2).any(axis=(1, 3)).ravel()
    colours = sorted(set(np.unique(blocks[land]).tolist()) - {0x0F}, key=lambda c: -luminance(c))
    hist = np.stack([(blocks == c).sum(axis=1) for c in colours], axis=1) if colours else np.zeros((len(blocks), 0), np.int64)
    # Small materials (lamps, vents, pods) weigh more, so a palette keeps them.
    weight = np.array([config.get('weights', {}).get(c, 1) for c in colours], np.int64)
    fixed = tuple(config.get('palettes', ()))
    if len(fixed) == 3:
        # Slots as given: a field can keep the slot order of its CP0031
        # palettes, so unchanged cells keep their CHR patterns.
        palettes = list(fixed)
    else:
        palettes = fit_palettes(hist[land] * weight, colours, fixed=fixed) if colours else [()] * 3
        palettes = [tuple(sorted(p, key=lambda c: -luminance(c))) for p in palettes]
    palettes = [tuple(p) + (0x0F,) * (3 - len(p)) for p in palettes]
    slots = np.array([[0x0F, *p] for p in palettes] + [list(hud_colours)], np.uint8)
    err = colour_error(np.arange(64), slots.ravel()).reshape(64, 4, 4)
    if colours:
        per_colour = np.array([[err[c, q].min() for q in range(3)] for c in colours], np.int64)
        total = (hist * weight).astype(np.int64) @ per_colour
        # A block also pays for its worst colour, so that a few pixels of one
        # material are not repainted in another material's colour.
        worst = np.where(hist[:, :, None] > 0, per_colour[None, :, :], 0).max(axis=1)
        attrs = (total + config.get('worst', 0) * worst).argmin(axis=1).astype(np.uint8)
    else:
        attrs = np.zeros(len(blocks), np.uint8)
    attrs[~land] = 3
    attrs = attrs.reshape(h // 2, w // 2)
    patterns = {bytes(16): 0}
    grid = np.zeros((h, w), np.uint8)
    for content, where in cells.items():
        for y, x in where:
            tile = err[picture[y * 8:y * 8 + 8, x * 8:x * 8 + 8], attrs[y // 2, x // 2]].argmin(axis=-1).astype(np.uint8)
            packed = pack(tile)
            if packed not in patterns:
                if len(patterns) >= 256:
                    raise ValueError('Gradius II field needs more than 256 BG tiles')
                patterns[packed] = len(patterns)
            grid[y, x] = patterns[packed]
    palette = b''.join(bytes(row) for row in slots[:3]) + hud
    return grid, attrs, b''.join(patterns).ljust(4096, b'\0'), palette


# Gradius II inks of the RC-758 fields, one entry per field that passed the
# comparison with the direct MSX conversion (CP0031); fields not listed keep
# that conversion. 'ink' gives the NES colour of each MSX colour (its place
# in the three-tone ramp of its material), 'dark' the rim colour of each
# material, 'rim' the materials that get that rim (all by default; with
# 'ink_rim' only drawn pixels take it, never a black notch), 'cracks'
# whether the thin black cracks inside a mass take that dark too, 'palettes'
# the three attribute palettes (light, mid, dark), each 16x16 block taking
# the one that draws it best, 'weights' how much a colour counts in that
# choice, 'worst' how much a block pays for its worst colour, 'bands' and
# 'lit' where the light of a ramp goes (over an MSX dither, on fold crests).
FIELDS = {
    # Organic rock: the MSX light red dither becomes a solid pale light (36)
    # over a salmon body (26), red shade and rim (16), the black cracks of the
    # MSX kept; the yellow bricks (38/26/16); the blue bubble walls keep white
    # tops, cyan and a solid blue body (20/2C/12), already Gradius II in CP0031.
    1: dict(main='red', cracks=False, rim=('red', 'yellow'),
            bands=dict(body_colour=8, light_colour=9, body=0x26, light=0x36, share=2),
            ink={6: 0x16, 10: 0x38, 11: 0x38, 7: 0x2C, 5: 0x12, 4: 0x12},
            dark=dict(red=0x16, yellow=0x16, white=0x16, magenta=0x16, blue=0x02, cyan=0x02, green=0x02),
            palettes=((0x36, 0x26, 0x16), (0x20, 0x2C, 0x12), (0x38, 0x26, 0x16)), weights={0x38: 4}),
    # Flesh walls: the salmon body (26) and red streaks (16) of CP0031, with
    # the light (36) on the crest of each fold between two streaks and a red
    # rim (16) around every wall; the blue chains keep white, cyan and blue; a
    # third palette (blue, salmon, cyan) draws the blocks where a chain
    # touches a wall, and each block is chosen by its worst colour so that
    # neither material is repainted in the other's colours. Slots follow the
    # CP0031 order (16 and 26 in slots 1 and 2), so the cells without a crest
    # or a rim keep the same CHR patterns.
    3: dict(main='red', cracks=False, rim=('red', 'yellow', 'white'), ink_rim=True,
            lit=dict(colour=9, strokes=(6, 8), reach=3, light=0x36),
            ink={9: 0x26, 8: 0x26, 6: 0x16, 11: 0x38, 15: 0x20, 7: 0x2C, 5: 0x12, 4: 0x12},
            dark=dict(red=0x16, yellow=0x16, white=0x16, magenta=0x16, blue=0x02, cyan=0x02, green=0x02),
            palettes=((0x16, 0x26, 0x36), (0x12, 0x2C, 0x20), (0x12, 0x26, 0x2C)), worst=4096),
}
