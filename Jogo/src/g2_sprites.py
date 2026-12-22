"""Redraw MSX sprite art in the Gradius II (Famicom) manner before it is packed.

The method is the one of the October art direction kit (convert_msx.py),
measured on 565 Gradius II frames:

* the silhouette and the size of every MSX frame are kept pixel for pixel;
* one Gradius II ramp per object, chosen by the main MSX hue: blue, cyan,
  white, grey and green craft take P0 20/22/02, red, orange and yellow craft
  take P1 20/27/16 (the two sprite palettes Gradius II uses for 72 % of its
  craft, and the first two sprite palettes of every flight here);
* tones: the dark slot is a coloured rim on the outer edge (all four sides)
  and the MSX internal detail (small holes, darker ink); the mid slot is the
  body; the light slot is the centre of each mass and the brighter MSX ink;
  1-pixel strokes keep the mid tone; tone shares follow the Gradius II class
  shares (enemy craft: 46 % dark, 23 % light);
* no anti-aliasing, no dithering.

Only colours change: the alpha channel of every picture is returned as it
came, so collision masks and silhouette audits read the same pixels.
"""
from collections import Counter
import os

import numpy as np
from PIL import Image

from assets import RGB

# Gradius II sprite ramps (slot 1 light, slot 2 mid, slot 3 dark).
P0 = (0x20, 0x22, 0x02)
P1 = (0x20, 0x27, 0x16)
QUOTA = {"craft": (0.46, 0.23), "bullet": (0.48, 0.23), "organic": (0.49, 0.21)}


def hue_family(rgb):
    r, g, b = (int(v) for v in rgb)
    hi, lo = max(r, g, b), min(r, g, b)
    if hi - lo < 48:
        return "white" if hi >= 200 else "grey"
    if hi == r:
        h = (60 * (g - b) / (hi - lo)) % 360
    elif hi == g:
        h = 60 * (b - r) / (hi - lo) + 120
    else:
        h = 60 * (r - g) / (hi - lo) + 240
    if h < 22 or h >= 330:
        return "red"
    if h < 70:
        return "yellow"
    if h < 165:
        return "green"
    if h < 200:
        return "cyan"
    if h < 265:
        return "blue"
    return "magenta"


def ramp_for(colours, palette=None):
    """Gradius II ramp of an object from the pixel count of its MSX inks.

    Warm inks (red, orange, yellow) against cool inks (blue, cyan, green),
    white and grey being neutral: the larger side picks P1 20/27/16 or P0
    20/22/02. Magenta organics take the Gradius II flesh ramp 36/24/04 when
    the flight palette holds it.
    """
    fam = Counter()
    for rgb, n in colours.items():
        fam[hue_family(rgb)] += n
    warm = fam["red"] + fam["yellow"]
    cool = fam["blue"] + fam["cyan"] + fam["green"]
    flesh = (0x36, 0x24, 0x04)
    if fam["magenta"] > max(warm, cool) and palette is not None and _has(palette, flesh):
        return flesh
    if warm + fam["magenta"] > cool:
        return P1
    return P0


def _has(palette, ramp):
    p = bytes(palette)
    return any(tuple(v & 63 for v in p[4 * k + 1:4 * k + 4]) == ramp for k in range(4))


def _shift(a, dy, dx, fill=False):
    out = np.full_like(a, fill)
    h, w = a.shape
    ys, yd = (slice(0, h - dy), slice(dy, h)) if dy >= 0 else (slice(-dy, h), slice(0, h + dy))
    xs, xd = (slice(0, w - dx), slice(dx, w)) if dx >= 0 else (slice(-dx, w), slice(0, w + dx))
    out[yd, xd] = a[ys, xs]
    return out


def _label(mask, diagonal=False):
    h, w = mask.shape
    lab = np.zeros((h, w), np.int32)
    n = 0
    steps = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    if diagonal:
        steps += [(1, 1), (1, -1), (-1, 1), (-1, -1)]
    for y in range(h):
        for x in range(w):
            if mask[y, x] and not lab[y, x]:
                n += 1
                stack = [(y, x)]
                lab[y, x] = n
                while stack:
                    a, b = stack.pop()
                    for dy, dx in steps:
                        c, d = a + dy, b + dx
                        if 0 <= c < h and 0 <= d < w and mask[c, d] and not lab[c, d]:
                            lab[c, d] = n
                            stack.append((c, d))
    return lab, n


def _distance(solid):
    """4-neighbour steps to the nearest transparent pixel; the frame border is outside."""
    big = 10 ** 6
    pad = np.pad(np.where(solid, big, 0).astype(np.int64), 1)
    h, w = solid.shape
    for _ in range(2):
        for y in range(1, h + 1):
            for x in range(1, w + 1):
                if pad[y, x]:
                    pad[y, x] = min(pad[y, x], pad[y - 1, x] + 1, pad[y, x - 1] + 1)
        for y in range(h, 0, -1):
            for x in range(w, 0, -1):
                if pad[y, x]:
                    pad[y, x] = min(pad[y, x], pad[y + 1, x] + 1, pad[y, x + 1] + 1)
    return pad[1:-1, 1:-1]


def tones(ink, opaque, luma, quota=QUOTA["craft"], hole_max=6):
    """Tone of every pixel: 0 transparent, 1 light, 2 mid, 3 dark."""
    outside, _ = _label(~opaque)
    border = (set(outside[0].tolist()) | set(outside[-1].tolist())
              | set(outside[:, 0].tolist()) | set(outside[:, -1].tolist()))
    holes = ~opaque & ~np.isin(outside, list(border - {0}))
    hl, nh = _label(holes)
    small = np.zeros_like(opaque)
    for i in range(1, nh + 1):
        m = hl == i
        if m.sum() <= hole_max:
            small |= m
    solid = opaque | small
    d = _distance(solid)
    edge = solid & (d == 1)
    near = np.zeros_like(solid)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            near |= _shift(d >= 2, dy, dx)
    thin = edge & ~near
    comp, nc = _label(solid, diagonal=True)
    h, w = opaque.shape
    centre = np.zeros((h, w), float)
    yy, xx = np.mgrid[0:h, 0:w]
    for i in range(1, nc + 1):
        m = comp == i
        dm = d[m].astype(float)
        cy, cx = yy[m].mean(), xx[m].mean()
        r = np.hypot(yy[m] - cy, xx[m] - cx)
        centre[m] = 0.6 * dm / max(1.0, dm.max()) + 0.4 * (1 - r / max(1.0, r.max()))
    counts = Counter(ink[opaque].tolist())
    base = counts.most_common(1)[0][0]
    forced = np.zeros((h, w), np.uint8)
    for c in counts:
        if c == base:
            continue
        m = (ink == c) & opaque
        if luma[c] > luma[base] + 25:
            forced[m] = 1
        elif luma[c] < luma[base] - 25:
            forced[m] = 3
    forced[small] = 3
    forced[edge & ~thin & (forced == 1)] = 0
    dark_share, light_share = quota
    tone = np.zeros((h, w), np.uint8)
    tone[solid] = 2
    tone[forced > 0] = forced[forced > 0]
    free = solid & (forced == 0)
    total = int(solid.sum())
    need_dark = max(0, int(round(dark_share * total)) - int((forced == 3).sum()))
    rim = free & edge & ~thin
    if rim.sum() <= need_dark:
        tone[rim] = 3
    else:
        ys, xs = np.nonzero(rim)
        order = np.argsort(centre[rim], kind="stable")
        keep = order[int(rim.sum()) - need_dark:]
        tone[ys[keep], xs[keep]] = 3
    need_light = max(0, int(round(light_share * total)) - int((forced == 1).sum()))
    cand = free & (tone == 2)
    inner = cand & ~edge
    pool = inner if inner.sum() >= need_light else cand
    if need_light and pool.any():
        ys, xs = np.nonzero(pool)
        order = np.argsort(-centre[pool], kind="stable")[:need_light]
        tone[ys[order], xs[order]] = 1
    # Holes filled as dark detail stay transparent: the silhouette is the MSX one.
    tone[~opaque] = 0
    return tone


def restyle(image, ramp=None, kind="craft"):
    """Gradius II version of one MSX RGBA picture, alpha unchanged."""
    im = image.convert("RGBA")
    px = np.asarray(im)
    opaque = px[:, :, 3] != 0
    if not opaque.any():
        return image
    rgb = [tuple(int(v) for v in p) for p in px[:, :, :3][opaque]]
    colours = Counter(rgb)
    ramp = ramp or ramp_for(colours)
    index = {c: i for i, c in enumerate(colours)}
    ink = np.zeros(opaque.shape, np.int32)
    ys, xs = np.nonzero(opaque)
    for y, x, c in zip(ys, xs, rgb):
        ink[y, x] = index[c]
    luma = {i: 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2] for c, i in index.items()}
    tone = tones(ink, opaque, luma, QUOTA.get(kind, QUOTA["craft"]))
    out = px.copy()
    for t, code in zip((1, 2, 3), ramp):
        out[:, :, :3][tone == t] = RGB[code & 63]
    return Image.fromarray(out, "RGBA")


def shaded_quota(kind, lum):
    """Tone shares of a class, shifted by the brightness of the MSX main ink.

    Colour variants of one MSX drawing (dark, medium and light red, or the
    blue, cyan and white flashes of a shot) land on one Gradius II ramp; the
    shares keep them apart: a white ink is mostly light, a dark ink mostly
    dark.
    """
    dark, light = QUOTA.get(kind, QUOTA["craft"])
    shift = (lum - 140.0) / 200.0
    return (min(0.70, max(0.15, dark - shift)), min(0.60, max(0.05, light + shift)))


def tone_picture(image, ramp=None, kind="craft", palette=None, shade=True):
    """Tones (0-3) and ramp of one MSX RGBA picture."""
    px = np.asarray(image.convert("RGBA"))
    opaque = px[:, :, 3] != 0
    rgb = [tuple(int(v) for v in p) for p in px[:, :, :3][opaque]]
    colours = Counter(rgb)
    ramp = ramp or ramp_for(colours, palette)
    index = {c: i for i, c in enumerate(colours)}
    ink = np.zeros(opaque.shape, np.int32)
    ys, xs = np.nonzero(opaque)
    for y, x, c in zip(ys, xs, rgb):
        ink[y, x] = index[c]
    luma = {i: 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2] for c, i in index.items()}
    main = index[colours.most_common(1)[0][0]]
    quota = shaded_quota(kind, luma[main]) if shade else QUOTA.get(kind, QUOTA["craft"])
    return tones(ink, opaque, luma, quota), ramp


def _old_piece(part, colours):
    """The 2-bit pattern the nearest-colour packer gives an RGBA 16x8 piece."""
    mask = part[:, :, 3] != 0
    err = ((part[:, :, :3].astype(np.int32)[:, :, None, None, :] - colours) ** 2 * [3, 5, 2]).sum(axis=4)
    group = int(err.min(axis=3)[mask].sum(axis=0).argmin())
    return np.where(mask, err[:, :, group].argmin(axis=2) + 1, 0).astype(np.uint8)


def _canonical(pattern, flips):
    options = [(pattern.tobytes(), 0)]
    if flips:
        options += [(pattern[:, ::-1].tobytes(), 1), (pattern[::-1].tobytes(), 2), (pattern[::-1, ::-1].tobytes(), 3)]
    return min(options)


def _orient(a, flip):
    return [a, a[:, ::-1], a[::-1], a[::-1, ::-1]][flip]


def group_ramps(art, groups, palette=None):
    """One ramp for every frame of an object: groups maps key -> object name."""
    counts = {}
    for key, picture in art:
        if key not in groups:
            continue
        px = np.asarray(picture.convert("RGBA"))
        seen = Counter(tuple(int(v) for v in p) for p in px[:, :, :3][px[:, :, 3] != 0])
        counts.setdefault(groups[key], Counter()).update(seen)
    chosen = {g: ramp_for(c, palette) for g, c in counts.items()}
    return {key: chosen[g] for key, g in groups.items() if g in chosen}


# Tones already given to a stored piece, by (flight palette, canonical 2-bit
# piece): a piece that two fields share keeps one drawing, so a shared OBJ
# sheet stores it once, and an audit that redraws the same art reads the
# same tones.
_FIXED = {}


def restyle_art(art, kind="craft", ramps=None, palette=None, flips=False, groups=None, shade=True):
    """Restyle the MSX entries of a list of (source key, picture).

    With the flight sprite palette, every 8x16 piece that the nearest-colour
    packer stored once (or once up to a flip when flips is set) is redrawn
    once: its tones are the majority of the tones of all its copies, so the
    redraw never needs more sprite patterns than the MSX conversion did.
    """
    ramps = dict(ramps or {})
    if groups:
        ramps.update({k: v for k, v in group_ramps(art, groups, palette).items() if k not in ramps})
    chosen = [i for i, (key, _) in enumerate(art) if "msx-" in key or key.startswith("MSX/")]
    if not chosen:
        return list(art)
    if palette is None:
        out = list(art)
        for i in chosen:
            key, picture = art[i]
            out[i] = (key, restyle(picture, ramps.get(key), kind))
        return out
    colours = RGB[np.array(list(palette)) & 63].astype(np.int32).reshape(4, 4, 3)[:, 1:]
    jobs = []
    votes = {}
    for i in chosen:
        key, picture = art[i]
        px = np.asarray(picture.convert("RGBA"))
        tone, ramp = tone_picture(picture, ramps.get(key), kind, palette, shade)
        pieces = []
        for y in range(0, px.shape[0], 16):
            for x in range(0, px.shape[1], 8):
                part = px[y:y + 16, x:x + 8]
                if part.shape[:2] != (16, 8) or not (part[:, :, 3] != 0).any():
                    continue
                old = _old_piece(part, colours)
                canon, flip = _canonical(old, flips)
                pieces.append((y, x, canon, flip))
                if (bytes(palette), canon) in _FIXED:
                    continue
                acc = votes.setdefault(canon, np.zeros((16, 8, 4), np.int64))
                t = _orient(tone[y:y + 16, x:x + 8], flip)
                np.add.at(acc, (np.arange(16)[:, None], np.arange(8)[None, :], t), 1)
        jobs.append((i, key, px, ramp, pieces))
    for canon, acc in votes.items():
        # Majority of the copies; ties prefer mid, then dark, then light.
        _FIXED[bytes(palette), canon] = np.array([2, 3, 1], np.uint8)[acc[:, :, [2, 3, 1]].argmax(axis=2)]
    out = list(art)
    for i, key, px, ramp, pieces in jobs:
        new = px.copy()
        for y, x, canon, flip in pieces:
            mask = _orient(np.frombuffer(canon, np.uint8).reshape(16, 8), flip) != 0
            tone = _orient(_FIXED[bytes(palette), canon], flip)
            block = new[y:y + 16, x:x + 8]
            for t, code in zip((1, 2, 3), ramp):
                block[:, :, :3][mask & (tone == t)] = RGB[code & 63]
        out[i] = (key, Image.fromarray(new, "RGBA"))
    folder = os.environ.get("NL_G2_GALLERY")
    if folder:
        # Evidence sheets: MSX / nearest colour / Gradius II, one per call.
        os.makedirs(folder, exist_ok=True)
        name = art[chosen[0]][0].replace("/", "_")[:60]
        gallery(art, out, palette, os.path.join(folder, f"{len(os.listdir(folder)):02d}_{name}.png"))
    return out


def packed_look(image, palette):
    """What the nearest-colour packer shows for a picture: per 8x16 piece the
    sprite palette with the least error, per pixel the nearest slot."""
    colours = RGB[np.array(list(palette)) & 63].astype(np.int32).reshape(4, 4, 3)[:, 1:]
    px = np.array(image.convert("RGBA"))
    out = px.copy()
    for y in range(0, px.shape[0], 16):
        for x in range(0, px.shape[1], 8):
            part = px[y:y + 16, x:x + 8]
            mask = part[:, :, 3] != 0
            if not mask.any():
                continue
            err = ((part[:, :, :3].astype(np.int32)[:, :, None, None, :] - colours) ** 2 * [3, 5, 2]).sum(axis=4)
            g = int(err.min(axis=3)[mask].sum(axis=0).argmin())
            col = colours[g][err[:, :, g].argmin(axis=2)]
            sub = out[y:y + 16, x:x + 8]
            sub[:, :, :3][mask] = col[mask]
    return Image.fromarray(out, "RGBA")


def gallery(art, new, palette, path, zoom=4, per_row=12):
    """Rows of MSX original, nearest-colour conversion and Gradius II redraw."""
    idx = [i for i, (k, _) in enumerate(art) if "msx-" in k or k.startswith("MSX/")]
    rows = []
    for s in range(0, len(idx), per_row):
        chunk = idx[s:s + per_row]
        rows += [[art[i][1] for i in chunk], [packed_look(art[i][1], palette) for i in chunk],
                 [packed_look(new[i][1], palette) for i in chunk]]
    if not rows:
        return
    width = max(sum(im.width * zoom + 8 for im in r) for r in rows) + 8
    height = sum(max(im.height for im in r) * zoom + 8 for r in rows) + 8
    sheet = Image.new("RGB", (width, height), (60, 60, 90))
    y = 4
    for r in rows:
        x = 4
        for im in r:
            tile = Image.new("RGB", im.size, (24, 24, 32))
            tile.paste(im, (0, 0), im)
            sheet.paste(tile.resize((im.width * zoom, im.height * zoom), Image.NEAREST), (x, y))
            x += im.width * zoom + 8
        y += max(im.height for im in r) * zoom + 8
    sheet.save(path)
