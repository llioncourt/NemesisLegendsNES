"""Flight panel glyphs.

The field panel is the Gradius II (Famicom) status bar: its whole 1 KiB CHR
bank $1A becomes the fourth background page, tiles $C0-$FF, byte for byte
but for the lives icon's colour 2 pixels (see PANEL_PALETTE).
$C0-$C9 digits, $CA-$E3 A-Z, $E4 lives icon, $E5-$FD meter labels and frame
cells, $FE-$FF the solid box that blinks on the selected slot.

The Gradius USA HUD source stays for the story, menu and ending numerals.
"""
from functools import lru_cache
from hashlib import sha256
from assets import cartridge

G2_PANEL_BANK = 0x1a
G2_PANEL_SHA256 = "552eeeac66182be2c82de9e83fe15b0e1e3d9477ee716aa8a7b09ab594ebb5f9"
# Gradius II BG palette 0 during play (CGRAM $3F00): black, white, light blue, light blue.
G2_PANEL_PALETTE = bytes.fromhex("0f202222")
# Our BG palette 3. The panel draws with colours 1 and 3 only (g2_panel moves
# the lives icon's colour 2 pixels to colour 3, the same light blue in
# Gradius II), so it looks the same; colour 2 is free and holds the orange
# dots of the star fields that share this palette (latis_style).
PANEL_PALETTE = bytes.fromhex("0f202722")
DIGIT0 = 0xc0
ICON = 0xe4
# Meter cells: six labels, a maxed slot (empty frame) and the lit box.
SLOT_TILES = (
    (0xe5, 0xe6, 0xe7, 0xe8),   # SPEED
    (0xe9, 0xea, 0xeb, 0xec),   # MISSILE
    (0xed, 0xee, 0xef, 0xf0),   # DOUBLE
    (0xf1, 0xf2, 0xf3, 0xf4),   # LASER
    (0xf5, 0xf6, 0xf7, 0xf8),   # OPTION
    (0xfb, 0xf9, 0xfa, 0xfd),   # ?
    (0xfb, 0xfc, 0xfc, 0xfd),   # maxed: empty frame
    (0xfe, 0xff, 0xff, 0xff),   # selected, lit half of the blink
)


def letter(ch):
    return DIGIT0 + (int(ch) if ch.isdigit() else 10 + ord(ch) - ord("A")) if ch != " " else 0


def score_line(pilot=1):
    """Gradius II score line, columns 2-29: 1P 0000000  HI SCORE 0000000."""
    return bytes(letter(c) for c in f"{pilot}P 0000000  HI SCORE 0000000")


@lru_cache(maxsize=1)
def g2_panel():
    _, rom = cartridge("NES", "gradius2")
    start = 16 + rom[4] * 16384 + G2_PANEL_BANK * 1024
    page = rom[start:start + 1024]
    if sha256(page).hexdigest() != G2_PANEL_SHA256:
        raise ValueError("Gradius II panel bank changed")
    # Colour 2 to colour 3 (both light blue in Gradius II): only the lives
    # icon uses colour 2.
    out = bytearray(page)
    for t in range(64):
        lo, hi = out[16 * t:16 * t + 8], out[16 * t + 8:16 * t + 16]
        two = bytes(h & ~l & 255 for l, h in zip(lo, hi))
        if any(two) and 0xc0 + t != ICON:
            raise ValueError(("Gradius II panel colour 2 outside the icon", hex(0xc0 + t)))
        out[16 * t:16 * t + 8] = bytes(l | w for l, w in zip(lo, two))
    return bytes(out)


def panel_palette():
    if PANEL_PALETTE[1] != G2_PANEL_PALETTE[1] or PANEL_PALETTE[3] != G2_PANEL_PALETTE[3]:
        raise ValueError("Panel palette differs from Gradius II")
    return PANEL_PALETTE


def panel_tables(db):
    """6502 tables of the native panel builder (bank of build_meter)."""
    return (db("hud_slot_tiles", [t for cell in SLOT_TILES for t in cell]) +
            db("hud_line", score_line()))


@lru_cache(maxsize=1)
def hud_source():
    _,rom=cartridge("NES","gradius")
    table=1660-2*15
    def offset(n):
        return 16+(int.from_bytes(rom[table+2*n:table+2*n+2],"little")&0x7fff)
    assert rom[offset(15):offset(15)+2]==bytes.fromhex("2384")
    palette=rom[offset(16)+2:offset(16)+10]
    if palette!=bytes.fromhex("0f12300f0f27300f"):raise ValueError("USA playfield HUD palette")
    source=[rom[offset(n)+(2 if n==15 else 0):offset(n)+(2 if n==15 else 0)+4] for n in (15,21,22,23,24,27)]
    unused=rom[offset(25):offset(25)+4]
    if rom[offset(17):offset(17)+2]!=bytes.fromhex("23a2") or rom[offset(18):offset(18)+2]!=bytes.fromhex("23b4"):
        raise ValueError("USA status line layout")
    base=16+rom[4]*16384+8192
    def tile(i,selected=False):
        planes=rom[base+16*i:base+16*(i+1)]
        ink=bytes(x&~y for x,y in zip(planes[:8],planes[8:]))
        light=bytes(y&~x for x,y in zip(planes[:8],planes[8:]))
        return ink+(bytes(x|y for x,y in zip(ink,light)) if selected else light)
    cells=b"".join(source)
    tiles=[bytes(16)]+[tile(i,active) for active in (False,True) for i in cells]
    tiles.extend(tile(i) for i in [*range(0x30,0x3a),0x61,0x66,0x64,0x65])
    tiles.extend(tile(i,active) for active in (False,True) for i in unused)
    return b"".join(tiles).ljust(2048,b"\0"),bytes([palette[0],palette[1],palette[2],palette[5]])


@lru_cache(maxsize=1)
def field_hud():
    """(resident page, logical ids). The page is the Gradius II bank itself.

    Logical ids keep the old numbering for the static users: 1-24 the six
    labels, 25-48 the lit box per slot, 49-58 digits, 59 icon, 60 P, 61 H,
    62 I, 63-66 maxed frame, 67-70 maxed and lit. Zero stays the field's
    transparent tile."""
    labels = [t for cell in SLOT_TILES[:6] for t in cell]
    lit = list(SLOT_TILES[7]) * 6
    ids = ([0] + labels + lit + [DIGIT0 + d for d in range(10)] +
           [ICON, letter("P"), letter("H"), letter("I")] + list(SLOT_TILES[6]) + list(SLOT_TILES[7]))
    if len(ids) != 71 or not set(ids[1:]) <= set(range(192, 256)):
        raise ValueError("Field HUD must fit in tile IDs $c0..$ff")
    return g2_panel(), bytes(ids)


def meter_tiles():
    """First pattern page, shared with the story and menu numeral fonts."""
    return hud_source()[0][:1024]
