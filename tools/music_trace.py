"""Per-tick sound register writes of every FM/SCC+ song, executed from the ROM's own 6502 code.

The script runs the cartridge's fm_score_step in py65 with the VRC7 PRG
windows ($8000 bank 3, $A000 bank 4, $C000 switched by $9000, $E000 fixed),
one call per sequencer tick, and records every write to the APU ($4000-$4017),
the VRC7 sound port ($9010/$9030) and $E000, with its value, per tick. Two
ROMs produce the same music when the traces are equal, whatever the cycle
timing of the code around them.

  python tools/music_trace.py ROM LISTING [TICKS] > trace.txt
  python tools/music_trace.py --compare ROM_A LIST_A ROM_B LIST_B [TICKS]

LISTING is the asm6f listing flight.asm.lst that the build keeps with
NL_KEEP_TEMP. Each song starts from cleared RAM with room 0.
"""
import hashlib, re, sys
from py65.devices.mpu6502 import MPU

BANK = 8192


def labels(path):
    text = open(path, encoding='latin-1').read()
    return {n: int(a, 16) for a, n in re.findall(r'^([0-9A-Fa-f]{5})\s+([A-Za-z_][A-Za-z_0-9]*):\s*$', text, re.M)}


class Cart:
    """VRC7 CPU space: 2 KiB RAM, 8 KiB WRAM, three switchable 8 KiB windows and the fixed bank."""
    def __init__(self, rom):
        self.prg = rom[16:16 + rom[4] * 16384]
        self.last = len(self.prg) // BANK - 1
        self.ram = bytearray(0x800)
        self.wram = bytearray(0x2000)
        self.window = {0x8000: 3, 0xa000: 4, 0xc000: 40}
        self.writes = []

    def __getitem__(self, a):
        a &= 0xffff
        if a < 0x2000:
            return self.ram[a & 0x7ff]
        if 0x6000 <= a < 0x8000:
            return self.wram[a - 0x6000]
        if a >= 0xe000:
            return self.prg[self.last * BANK + (a & 8191)]
        if a >= 0x8000:
            return self.prg[self.window[a & 0xe000] * BANK + (a & 8191)]
        return 0

    def __setitem__(self, a, v):
        a &= 0xffff
        if a < 0x2000:
            self.ram[a & 0x7ff] = v
        elif 0x6000 <= a < 0x8000:
            self.wram[a - 0x6000] = v
        elif a == 0x9000:
            self.window[0xc000] = v & 63
        elif a in (0x8000, 0x8008, 0x8010):
            self.window[0x8000 if a == 0x8000 else 0xa000] = v & 63
            self.writes.append(('prg', a, v))
        elif 0x4000 <= a <= 0x4017 or a in (0x9010, 0x9030, 0xe000):
            self.writes.append((a, v))


def trace(rom, names, ticks=3000, songs=None, cycles=None):
    """song -> list of per-tick write tuples. cycles, a dict, receives song -> (total, worst tick)."""
    count = (names['fm_dir_lo'] - names['fm_dir_bank'])
    out = {}
    for song in (songs if songs is not None else range(count)):
        cart = Cart(rom)
        cpu = MPU(memory=cart)
        per_tick = []
        total = worst = 0
        for tick in range(ticks):
            cart.writes = []
            # RTS from fm_score_step lands on $07F0, an address the music code never runs.
            cart.ram[0x1fe] = 0xef
            cart.ram[0x1ff] = 0x07
            cpu.sp = 0xfd
            cpu.a = song
            cpu.x = cpu.y = 0
            cpu.p = 0x24
            cpu.pc = names['fm_score_step']
            steps = 0
            start = cpu.processorCycles
            while cpu.pc != 0x07f0:
                cpu.step()
                steps += 1
                if steps > 200000:
                    raise ValueError(('Runaway music step', song, tick))
            spent = cpu.processorCycles - start
            total += spent
            worst = max(worst, spent) if tick else worst
            per_tick.append(tuple(cart.writes))
        out[song] = per_tick
        if cycles is not None:
            cycles[song] = (total, worst)
    return out


def digest(per_tick):
    return hashlib.sha256(repr(per_tick).encode()).hexdigest()[:16]


def main():
    if sys.argv[1] == '--compare':
        a, la, b, lb = sys.argv[2:6]
        ticks = int(sys.argv[6]) if len(sys.argv) > 6 else 3000
        ca, cb = {}, {}
        ta = trace(open(a, 'rb').read(), labels(la), ticks, cycles=ca)
        tb = trace(open(b, 'rb').read(), labels(lb), ticks, cycles=cb)
        same = 0
        for song in ta:
            x, y = ta[song], tb.get(song)
            first = next((t for t in range(ticks) if y is None or x[t] != y[t]), None)
            writes = sum(map(len, x))
            print(f'song {song:2d}: {writes:6d} writes in {ticks} ticks, digest {digest(x)} / {digest(y) if y else None}'
                  + ('  same' if first is None else f'  FIRST DIFFERENT TICK {first}')
                  + f'  cycles {ca[song][0]} / {cb[song][0]}, worst tick {ca[song][1]} / {cb[song][1]}')
            same += first is None
        print(f'cycles in all songs: {sum(v[0] for v in ca.values())} / {sum(v[0] for v in cb.values())}; '
              f'songs where B costs more: {[s for s in ca if cb[s][0] > ca[s][0]]}; '
              f'songs whose worst tick grew: {[s for s in ca if cb[s][1] > ca[s][1]]}')
        print(f'{same} of {len(ta)} songs identical tick by tick')
        return 0 if same == len(ta) else 1
    rom, listing = sys.argv[1:3]
    ticks = int(sys.argv[3]) if len(sys.argv) > 3 else 3000
    for song, per_tick in trace(open(rom, 'rb').read(), labels(listing), ticks).items():
        for t, w in enumerate(per_tick):
            if w:
                print(song, t, ' '.join(f'{a:04x}={v:02x}' if isinstance(a, int) else f'{a}:{v}' for a, v in
                                        ((x[0], x[1]) if len(x) == 2 else (x[1], x[2]) for x in w)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
