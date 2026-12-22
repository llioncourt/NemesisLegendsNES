"""Gradius II (Famicom) art standard for the fields of the first Nemesis.

The same method as the approved Salamander fields (latis_style.py): every
picture is still drawn from the MSX characters at the same places; each MSX
colour takes its place in the three-tone ramp of its material, the rim of
every mass takes the dark of its material, several materials can share an
attribute palette, stars keep their dots on the HUD palette, and each MSX
character gets one inked pattern voted over all its appearances.

Only the fields listed in FIELDS take this path; the others keep the direct
conversion of the MSX colours (encode_background), byte for byte.
"""
import numpy as np

# Fields inked in the Gradius II standard in the build. Empty for now: the
# configs below work, but the first and fourth fields need more distinct BG
# patterns than the direct conversion (85 against 78 and 79 against 73), and
# the free cells of those flight fields are lent to Nemesis 3
# (latis_fields.field_spares); with fewer of them the caption decks of
# RC-764 no longer fit. Fields 2, 5, 7 and 8 are drafts that have not been
# through a build. Move an entry from TRIAL to FIELDS once the cartridge has
# room and the owner approves it (see docs/vrc7/arte-n1n2.md).
FIELDS = {}

# Configs per field (MSX stage slot), keys as in latis_style.FIELDS: 'ink'
# gives the NES colour of each MSX colour (its place in the three-tone ramp
# of its material), 'dark' the rim colour of each material, 'rim' the
# materials that get that rim, 'cracks' whether thin black cracks take it,
# 'palettes' the attribute palettes (light, mid, dark).
RED_ROCK = dict(main='red', cracks=False, rim=('red', 'green'),
                ink={6: 0x16, 8: 0x26, 9: 0x36, 2: 0x2A, 3: 0x2A, 12: 0x1A},
                dark=dict(red=0x16, yellow=0x16, white=0x00, magenta=0x16, blue=0x02, cyan=0x0C, green=0x0A),
                palettes=((0x36, 0x26, 0x16), (0x2A, 0x1A, 0x0A), (0x2A, 0x26, 0x16)))
TRIAL = {
    # Volcanic rock and forest of the first and fourth fields: salmon body
    # (26) over the red of the MSX texture (16), pale light (36) where the MSX
    # lights the rock, red rim; the trees in the Gradius II green (2A light,
    # 1A shade) with a dark green rim (0A); rock and trees share a palette
    # where they meet (green, salmon, red rim).
    1: RED_ROCK,
    4: RED_ROCK,
    # Stone pillars of the second field: white stones in the Gradius II rock
    # ramp (20 light, 10 shade, 00 rim), the red pillars 36/26/16.
    2: dict(main='white', cracks=False, rim=('white', 'red', 'blue'),
            ink={15: 0x20, 14: 0x10, 5: 0x10, 4: 0x00, 9: 0x36, 8: 0x26, 6: 0x16},
            dark=dict(red=0x16, yellow=0x16, white=0x00, magenta=0x16, blue=0x00, cyan=0x00, green=0x00),
            palettes=((0x20, 0x10, 0x00), (0x36, 0x26, 0x16), (0x20, 0x26, 0x00))),
    # Bones of the fifth field: white and grey bone, dark grey rim.
    5: dict(main='white', cracks=False, rim=('white',),
            ink={15: 0x20, 14: 0x10},
            dark=dict(red=0x16, yellow=0x16, white=0x00, magenta=0x16, blue=0x00, cyan=0x00, green=0x00),
            palettes=((0x20, 0x10, 0x00),)),
    # Crystal of the seventh field: white tops, cyan, blue body (20/2C/12);
    # the lattice in the Gradius II blue (22/12/02).
    7: dict(main='blue', cracks=False, rim=('blue', 'cyan', 'white'),
            ink={15: 0x20, 14: 0x20, 7: 0x2C, 5: 0x22, 4: 0x12},
            dark=dict(red=0x16, yellow=0x16, white=0x12, magenta=0x16, blue=0x02, cyan=0x12, green=0x02),
            palettes=((0x20, 0x2C, 0x12), (0x22, 0x12, 0x02))),
    # Pipes of the fortress: cyan light, blue body, navy rim; white details.
    8: dict(main='blue', cracks=False, rim=('blue', 'cyan'),
            ink={4: 0x12, 5: 0x22, 7: 0x2C, 15: 0x20, 11: 0x38, 9: 0x36, 6: 0x16},
            dark=dict(red=0x16, yellow=0x16, white=0x02, magenta=0x16, blue=0x02, cyan=0x02, green=0x02),
            palettes=((0x2C, 0x12, 0x02), (0x20, 0x22, 0x02))),
}


def msx_colours(image, palette):
    """TMS9918 colour index of every pixel of an MSX picture (black is 1)."""
    rgb = np.asarray(image.convert("RGB")).astype(np.int32)
    table = {tuple(int(v) for v in c): i for i, c in reversed(list(enumerate(palette)))}
    table[(0, 0, 0)] = 1
    flat = rgb.reshape(-1, 3)
    keys = flat[:, 0] * 65536 + flat[:, 1] * 256 + flat[:, 2]
    lut = {r * 65536 + g * 256 + b: i for (r, g, b), i in table.items()}
    out = np.array([lut[k] for k in keys.tolist()], np.uint8).reshape(rgb.shape[:2])
    return out


def field_background(slot, image, palette, config=None):
    """(tiles, attributes, patterns, palette) of a listed field, in the layout
    of assets.encode_background."""
    from hud import panel_palette
    from latis_style import background_art
    col = msx_colours(image, palette)
    h, w = col.shape
    pad = (-w) % 32
    if pad:
        col = np.pad(col, ((0, 0), (0, pad)), constant_values=1)
    rows = (h + 15) // 16 * 16
    if rows != h:
        col = np.pad(col, ((0, rows - h), (0, 0)), constant_values=1)
    cells = {}
    for y in range(col.shape[0] // 8):
        for x in range(col.shape[1] // 8):
            cells.setdefault(col[8 * y:8 * y + 8, 8 * x:8 * x + 8].tobytes(), []).append((y, x))
    grid, attrs, sheet, pal = background_art(col, cells, config or FIELDS[slot], panel_palette())
    return grid[:h // 8, :w // 8], attrs, sheet, pal
