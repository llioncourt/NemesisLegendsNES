"""Record every enemy that enters a first-Nemesis room in ares_sf.

Same route and the same inputs as tools/ares_smoke.py (Konami code, INVINCIBLE,
Stage Select, launch, fire while weaving for 2400 frames), so the pictures at
frames 300, 1200 and 2399 compare with the smoke test captures. Each frame
the twelve actor slots ($0320 types, $032C X, $0338 Y) and the MSX distance
($78/$79) are read from CPU RAM; every slot that changes from empty to a type
is written as one line of OUTDIR/cCsSS_spawns.tsv: frame, distance, slot,
type, X, Y. A slot that a leaving actor frees and a new one takes in the same
update keeps its type, so a jump of more than 6 pixels to the right (no
actor moves faster than 4 per update) also counts as a new entry. With
--quieto the ship does not fire or move after the launch, so no entry is
lost to a shot at the right edge. The ares_sf E/S log goes to OUTDIR/cCsSS.io for qa/lag.py.

  python tools/n1_ares_formacoes.py ROM OUTDIR 0:0 0:1 [--frames 300,1200,2399] [--length 2400]
"""
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, os.environ.get('ARES_SF_TOOLS', str(Path(__file__).resolve().parents[2] / 'ares_sf' / 'tools')))
from aressf import Bot  # noqa: E402

U, D, L, R, A, B, ST = 1, 2, 4, 8, 16, 32, 128
ENEMY, ENEMY_X, ENEMY_Y, DISTANCE = 0x320, 0x32c, 0x338, 0x78


def rgb(px):
    return np.stack([(px >> 16) & 255, (px >> 8) & 255, px & 255], axis=2).astype(np.uint8)


def room(rom, out, chapter, stage, frames=2400, shots=(300, 1200, 2399), quiet=False):
    tag = f'c{chapter}s{stage:02d}'
    with Bot(str(rom), system='Famicom', env={'ARES_FC_IOLOG': str(out / (tag + '.io'))}) as bot:
        state = {}

        def run(n, mask=0):
            for _ in range(n):
                state['px'], _ = bot.frame(mask, 0)

        def tap(mask, hold=4, gap=8):
            run(hold, mask)
            run(gap, 0)
        run(240)
        tap(ST, 6, 90)
        run(200)
        for m in (U, U, D, D, L, R, L, R, B, A):
            tap(m, 4, 4)
        run(30)
        tap(D); tap(D); tap(A, 4, 10); tap(D); tap(D); tap(A, 4, 30)
        for _ in range(chapter):
            tap(R, 4, 10)
        tap(D)
        for _ in range(stage):
            tap(R, 4, 6)
        tap(D); tap(A, 4, 0)
        previous = [0]*12
        last_x = [0]*12
        lines, steps, column = [], [], None
        for f in range(frames):
            phase = (f // 90) % 4
            run(1, 0 if quiet else (B if f & 2 else 0) | (U if phase == 1 else D if phase == 3 else 0))
            lo, hi = bot.mem('CPU RAM', DISTANCE, 2)
            if lo + 256*hi != column:
                column = lo + 256*hi
                steps.append(f'{f}\t{column}')
            kinds = list(bot.mem('CPU RAM', ENEMY, 12))
            xs = list(bot.mem('CPU RAM', ENEMY_X, 12))
            new = [s for s in range(12) if kinds[s] and (kinds[s] != previous[s] or xs[s] > last_x[s] + 6)]
            if new:
                ys = bot.mem('CPU RAM', ENEMY_Y, 12)
                for slot in new:
                    lines.append(f'{f}\t{lo + 256*hi}\t{slot}\t{kinds[slot]}\t{xs[slot]}\t{ys[slot]}')
            previous, last_x = kinds, xs
            if f in shots:
                Image.fromarray(rgb(state['px'])).save(out / f'{tag}_f{f}.png')
    (out / (tag + '_spawns.tsv')).write_text('frame\tdistance\tslot\ttype\tx\ty\n' + '\n'.join(lines) + '\n')
    (out / (tag + '_distance.tsv')).write_text('frame\tdistance\n' + '\n'.join(steps) + '\n')
    return len(lines)


def main():
    args = sys.argv[1:]
    shots, length = (300, 1200, 2399), 2400
    quiet = '--quieto' in args
    if quiet:
        args.remove('--quieto')
    if '--length' in args:
        i = args.index('--length')
        length = int(args[i+1])
        del args[i:i+2]
    if '--frames' in args:
        i = args.index('--frames')
        shots = tuple(int(v) for v in args[i+1].split(','))
        del args[i:i+2]
    rom, out = Path(args[0]), Path(args[1])
    out.mkdir(parents=True, exist_ok=True)
    for pick in args[2:]:
        chapter, stage = map(int, pick.split(':'))
        print(f'c{chapter}s{stage:02d}', room(rom, out, chapter, stage, length, shots, quiet), 'entradas', flush=True)


if __name__ == '__main__':
    main()
