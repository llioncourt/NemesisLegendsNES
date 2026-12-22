"""Enemy formations of the first Nemesis (MSX RC-742), read from the cartridge.

Every table is located through the instruction that reads it in the complete
disassembly (vendor/msx-gradius/src), and the instruction bytes are checked
before the table is trusted, as the other stage modules of this build do.
Addresses are the executed ones: bank 0 at $4000, banks 1/4 at $6000,
banks 2/5/7/9/11 at $8000 and banks 3/6/8/10/12 at $A000.

The result is a dictionary per MSX stage (1..12) with every producer that
puts enemies or prizes on the screen:

  tandas      p03:$A50E  six-member groups before distance $80 ($40 in stage 8)
  sectors     p03:$A38D  one bit mask per 32 columns, six group producers
  groups      p03:$A438..$A6BF  the six producers' counts, rows, sides and waits
  walls       p03:$ABF3  rock walls (stages 2 and 8)
  rain        p03:$AB86  the rock shower that closes stage 2
  cannons     p02:$90D1  ground and ceiling cannons, object type 1
  background  p01:$62D9  hatches (types 1/2) and moais (stage 3, types 3..6)
  chasers     p03:$AF2C  stage 7 script, object type $0D
  bouncers    p03:$B8A1  stage 5 script, object type $1B
  prizes      p00:$5D81  bonus stages 9..12, object types $16..$19
  pieces      p02:$8E77  the five falling-object launchers (stages 1 and 4)
  ending      p01:$6CEF  the stage machine: eruptions, mid encounters, bosses
"""
from functools import lru_cache
import struct

from assets import cartridge

# Stage 1 producers that room 0 cannot draw yet: bit 0 (the type 3 pair) and
# bit 1 (the type 4 row) need 14 tile pairs that its pattern windows lack.
N1_WITHHELD = 3

WINDOW = {0: 0x4000, 1: 0x6000, 4: 0x6000, 2: 0x8000, 5: 0x8000, 7: 0x8000, 9: 0x8000, 11: 0x8000,
          3: 0xa000, 6: 0xa000, 8: 0xa000, 10: 0xa000, 12: 0xa000}
DEFAULT = {0x4000: 0, 0x6000: 1, 0x8000: 2, 0xa000: 3}


class Msx:
    def __init__(self):
        self.row, self.raw = cartridge("MSX", "gradius")

    def at(self, addr, bank=None):
        if bank is None:
            bank = DEFAULT[addr & 0xe000]
        if WINDOW[bank] != addr & 0xe000:
            raise ValueError(("Bank does not execute at this address", bank, hex(addr)))
        return bank*8192 + (addr & 8191)

    def byte(self, addr, bank=None):
        return self.raw[self.at(addr, bank)]

    def word(self, addr, bank=None):
        return struct.unpack_from("<H", self.raw, self.at(addr, bank))[0]

    def block(self, addr, n, bank=None):
        p = self.at(addr, bank)
        return list(self.raw[p:p+n])

    def code(self, addr, hexbytes, bank=None):
        want = bytes.fromhex(hexbytes)
        got = bytes(self.block(addr, len(want), bank))
        if got != want:
            raise ValueError(("MSX instruction changed", hex(addr), got.hex(), hexbytes))

    def imm(self, addr, opcode, bank=None):
        if self.byte(addr, bank) != opcode:
            raise ValueError(("MSX opcode", hex(addr), hex(self.byte(addr, bank)), hex(opcode)))
        return self.byte(addr+1, bank)

    def operand(self, addr, opcode, bank=None):
        if self.byte(addr, bank) != opcode:
            raise ValueError(("MSX opcode", hex(addr), hex(self.byte(addr, bank)), hex(opcode)))
        return self.word(addr+1, bank)


def triples(m, base, stage, bank):
    """Rows of [distance lo, distance hi, data] closed by distance $FFFF."""
    ptr = m.word(base + 2*stage, bank)
    rows = []
    while m.word(ptr, bank) != 0xffff:
        rows.append((m.word(ptr, bank), m.byte(ptr+2, bank)))
        ptr += 3
        if len(rows) > 400:
            raise ValueError(("Unterminated MSX script", hex(base), stage))
    return rows


@lru_cache(maxsize=1)
def formations():
    m = Msx()
    out = {"msx_sha256": m.row["sha256"], "stages": {}}
    # Difficulty: p00:$41A3 sets E111 = 4*round + stage - 1 (stage 9+ from E066)
    # at every stage start; p03:$A09C/$A0C1/$A0CB raise it with missile,
    # option and shield. The VRC7 build fixes 5 in stages 1-4.
    m.code(0x41a3, "3a61e0fe093012")
    m.code(0x420e, "3e4032")                        # E129 = $40: tandas and sectors wait 64 frames
    startup = m.imm(0x420e, 0x3e)

    # Tandas, p03:$A50E-$A5AF.
    m.code(0xa50e, "3a00e1a7c8")                    # only on steps with a new column
    limit = m.operand(0xa516, 0x11)
    m.code(0xa519, "3a61e0fe08")
    last_stage, short_limit = m.imm(0xa51c, 0xfe), m.imm(0xa520, 0x1e)
    grid = m.imm(0xa525, 0xe6)
    members = m.imm(0xa562, 0x3e)
    space = m.imm(0xa509, 0xfe)
    entry_x = m.imm(0xa4ee, 0x16)
    gaps = {"type_2": m.imm(0xa4ca, 0x06), "type_C": m.imm(0xa4d0, 0x06),
            "pair_first": m.imm(0xa4d6, 0x06), "pair_second": m.imm(0xa4df, 0x06)}
    heights = {"top": m.imm(0xa598, 0x3e), "bottom": m.imm(0xa59d, 0x3e),
               "type_A": [m.imm(0xa5a0, 0x3e), m.imm(0xa5a5, 0x3e)],
               "type_C": [m.imm(0xa5a8, 0x3e), m.imm(0xa5ad, 0x3e)]}
    kinds_base = m.operand(0xa531, 0x21)
    tanda = dict(limit=limit, stage8_limit=short_limit, grid=grid, members=members,
                 start_when_live_below=space, x=entry_x, gaps=gaps, heights=heights)

    # Sector masks and the six producers, p03:$A359-$A6BF.
    m.code(0xa359, "cd8da31ff5dc38a4f11ff5dc6fa4f11ff5dc0da6f11ff5dc48a6f11ff5dcd7a5f11fdc79a6")
    sector_base = m.operand(0xa390, 0x21)
    marks = m.block(m.operand(0xa5bf, 0x21), 16)
    groups = {
        "bit0_pair": dict(type=m.imm(0xa45c, 0x3e), xy=[divmod(m.operand(0xa45e, 0x11), 256),
                          divmod(m.operand(0xa467, 0x11), 256)], wait="$70-2*d",
                          wait_base=m.imm(0xa4a0, 0xd6), live_limit=m.imm(0xa444, 0xfe)),
        "bit1_row": dict(type=m.imm(0xa48b, 0x3e), x=m.imm(0xa487, 0x16), gap=m.imm(0xa479, 0x36),
                         rows=m.block(m.operand(0xa480, 0x21), 4),
                         count_by_difficulty=m.block(m.operand(0xa493, 0x11), 16), wait="$70-2*d"),
        "bit2_left": dict(type=m.imm(0xa635, 0x3e), x=m.imm(0xa630, 0x16), count=m.imm(0xa63a, 0x36),
                          rows=m.block(m.operand(0xa627, 0x21), 8), wait="$70-4*d",
                          wait_base=m.imm(0xa61d, 0xd6)),
        "bit3_bottom": dict(type=m.imm(0xa66e, 0x3e), y=m.imm(0xa662, 0x1e), x=m.imm(0xa664, 0x16),
                            last_x=m.imm(0xa669, 0x16), count=m.imm(0xa673, 0x36), wait="$60-4*d",
                            wait_base=m.imm(0xa658, 0xd6)),
        "bit4_flock": dict(type=m.imm(0xa5fb, 0x3e), x=m.imm(0xa5f7, 0x16), count=m.imm(0xa60a, 0x36),
                           gap=m.imm(0xa5e2, 0x36), rest=m.imm(0xa5ea, 0x36),
                           rows=[m.imm(0xa5f0, 0x1e), m.imm(0xa5f5, 0x1e)]),
        "bit5_mixed": dict(types=[m.imm(0xa6b5, 0x3e), m.imm(0xa6a1, 0x3e)], count=m.imm(0xa6ba, 0x36),
                           wait="$50-4*d", wait_base=m.imm(0xa689, 0xd6),
                           ship_split=m.imm(0xa6a9, 0xfe), rows=[m.imm(0xa6ab, 0x1e), m.imm(0xa6af, 0x1e)],
                           bottom_row=m.imm(0xa69d, 0x1e)),
    }

    # Rock walls, p03:$ABF3-$AC8D.
    m.code(0xabff, "3a61e0fe02ca13acfe08c0")
    wall_rows = m.block(0xac7c, 5)
    walls = {2: dict(list=m.operand(0xac13, 0x21), count=m.operand(0xac16, 0x01) >> 8, stones=5),
             8: dict(list=m.operand(0xac0a, 0x21), count=m.operand(0xac0d, 0x01) >> 8, stones=3)}
    for st, w in walls.items():
        entries = [m.word(w["list"] + 2*i) for i in range(w["count"])]
        w["entries"] = [dict(distance=v & 0x7fff, x=m.imm(0xac45, 0x3e) if v & 0x8000 else m.imm(0xac40, 0x3e))
                        for v in entries]
        w["rows"] = wall_rows[::-1][:w["stones"]] if st == 2 else wall_rows[1:4][::-1]

    # Rain, p03:$AB86-$ABF3.
    rain_ptr = m.operand(0xabc6, 0x21)
    rain = dict(duration=m.operand(0xab89, 0x01), cadence="$14-d", cadence_base=m.imm(0xab97, 0xd6),
                doors=[tuple(m.block(rain_ptr + 2*i, 2)) for i in range(16)], type=m.imm(0xabce, 0x3e))

    # Cannons, p02:$90D1. Y = 8*(c&$1F), X = $F8, variant from bits 6 and 7.
    m.code(0x90e3, "e61f878787")
    cannon_base = m.operand(0x90d4, 0x21)
    m.code(0x6c2b, "3a22e14faf")
    drawings = m.block(m.operand(0x9141, 0x21), 48)
    # Background objects, p01:$62D9. Stage 3 kinds come from bits 6/7.
    m.code(0x6324, "3a61e0fe0328")
    background_base = m.operand(0x62dc, 0x21)
    # Stage 7 script, p03:$AF2C, nine bits of distance per word.
    chaser_base = m.operand(0xaf2c, 0x21)
    # Stage 5 bouncers, p03:$B8A1, ten bits of distance per word.
    bouncer_base = m.operand(0xb8a1, 0x21)
    bouncer_rows = m.block(m.operand(0xb88c, 0x21), 3)
    # Bonus prizes, p00:$5D95, read with stages 9..12 only.
    m.code(0x5d41, "3a61e0fe09d8")
    prize_base = m.operand(0x5d95, 0x21)
    # The five launchers, p02:$8E77.
    piece_ptr = m.operand(0x8e8e, 0x21)
    pieces = [tuple(m.block(piece_ptr + 2*i, 2)) for i in range(m.imm(0x8e95, 0x06))]

    for st in range(1, 13):
        s = {}
        if st <= 8:
            kinds = m.byte(kinds_base + st)
            s["tanda_kinds"] = kinds
            s["sectors"] = m.block(m.word(sector_base + 2*st), 16)
        # p02:$90EE: bits 6/7 are the mark (0 plain, 1 and 2 leave a capsule);
        # p01:$6C2B: bits 5/6 pick one of four drawings, each with its own row in
        # the table at p02:$9205 (twelve stages per row) and its own firing arc.
        s["cannons"] = [dict(distance=d, y=8*(c & 31), mark=(1 + (c >> 7 & 1)) if c & 64 else 0,
                             drawing=(2 if c & 32 else 0) + (0 if c & 64 else 1), raw=c)
                        for d, c in triples(m, cannon_base, st, 2)]
        s["cannon_patterns"] = [drawings[12*v + st - 1] for v in range(4)]
        if st <= 11:     # stage 12 reads its pointer from the stage 1 list and finds $FFFF-free ROM
            if st == 5:
                s["background"] = "bank 3 turrets (p03:$B49E)"
            else:
                rows = triples(m, background_base, st, 1)
                s["background"] = [dict(distance=d, y=8*(c & 31),
                                        kind=((c >> 6) & 3) + 3 if st == 3 else (2 if c & 128 else 1), raw=c)
                                   for d, c in rows]
        if st == 7:
            ptr, chasers = chaser_base, []
            while m.word(ptr) != 0xffff:
                lo, hi = m.block(ptr, 2)
                chasers.append(dict(distance=lo + 256*(hi & 1), y=hi & 0xf8, variant=(hi >> 1) & 3))
                ptr += 2
            s["chasers"] = chasers
        if st == 5:
            ptr, bouncers = bouncer_base, []
            while m.word(ptr) != 0xffff:
                lo, hi = m.block(ptr, 2)
                band = (hi >> 2) & 31
                y = 8 if not band & 1 else bouncer_rows[(band >> 3) & 3] if (band >> 3) & 3 < 3 else None
                bouncers.append(dict(distance=lo + 256*(hi & 3), band=band, y=y))
                ptr += 2
            s["bouncers"] = bouncers
        if st >= 9:
            ptr, prizes = m.word(prize_base + 2*st, 12), []
            while m.word(ptr + 1, 12) != 0xffff:
                c, d = m.byte(ptr, 12), m.word(ptr + 1, 12)
                adjust = (c & 3) + 3
                prizes.append(dict(distance=d, y=c & 0xf8, type=adjust + 0x13 if c & 4 else 0x19, adjust=adjust))
                ptr += 3
            s["prizes"] = prizes
        if st in walls:
            s["walls"] = walls[st]
        out["stages"][st] = s
    out["stages"][2]["rain"] = rain
    out["startup_frames"] = startup
    out["tanda"] = tanda
    out["groups"] = groups
    out["marks"] = marks
    out["pieces"] = dict(positions_yx=pieces, stage1=m.operand(0x6d04, 0x11), stage4=m.operand(0x6e6b, 0x11),
                         period="$5C-4*d", period_base=m.imm(0x8e85, 0xd6))
    # Stage machines, p01:$6CEF-$6FB9: the distances and limits in their code.
    out["ending"] = {
        1: dict(pieces=m.operand(0x6d04, 0x11), eruption="at the scroll stop", eruption_count=m.operand(0x6d15, 0x21),
                limit_after=m.operand(0x6d36, 0x21), boss="Big Core"),
        2: dict(rain="at the scroll stop", limit_after=m.operand(0x6d97, 0x21), boss="Big Core"),
        3: dict(second_round_boss_at=m.operand(0x6dcd, 0x11),
                first="boss routine 1 (the four-lane ships) at the scroll stop",
                limit_after=m.operand(0x6e04, 0x21), boss="Big Core"),
        4: dict(eruption=m.operand(0x6e3e, 0x11), eruption_count=m.operand(0x6e48, 0x21),
                pieces=m.operand(0x6e6b, 0x11), mid="boss routine 5 (the formation) at the scroll stop",
                limit_after=m.operand(0x6e97, 0x21), boss="Big Core"),
        5: dict(first="long flock $1D at the scroll stop", second="big flock $1E",
                limit_after=m.operand(0x6edf, 0x21), boss="Big Core"),
        6: dict(boss_from=m.operand(0x6efd, 0x11), boss="tentacle cores"),
        7: dict(boss="fortress cannon at the scroll stop"),
        8: dict(boss_at=m.operand(0x6f50, 0x11), boss="final fortress"),
    }
    return out


def cart_y(msx_y):
    """MSX sprite rows to the VRC7 field: the ship's clamps 3..165 become 43..205."""
    return msx_y + 40


def cart_x(msx_x):
    """MSX sprite columns are the upper-left corner; NES metasprites are centred."""
    return msx_x + 8


if __name__ == "__main__":
    import json
    print(json.dumps(formations(), indent=1, default=str)[:4000])
