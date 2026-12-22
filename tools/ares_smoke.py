"""Smoke test of the VRC7 ROM in ares_sf, one Stage Select room per run.

The bot opens Silicon Forge with the Konami code, turns INVINCIBLE on, picks
CHAPTER and STAGE, launches, then holds a firing and weaving pattern. It flags
a frozen picture, runaway $2007 writes (ARES_FC_IOLOG) and a fall back to the
title. Rooms: chapter 0 Nemesis 0-11, 1 Nemesis 2 0-15, 2 Salamander 0-6,
3 Nemesis 3 0-10.

  python tools/ares_smoke.py ROM OUTDIR            all 46 rooms
  python tools/ares_smoke.py ROM OUTDIR 3:0 2:4    chosen rooms

ARES_SF_TOOLS points at llioncourt/ares_sf/tools (default ../ares_sf/tools).
Each room writes OUTDIR/cCsSS.json and three PNGs.
"""
import hashlib, json, os, sys
from pathlib import Path
import numpy as np
from PIL import Image

sys.path.insert(0, os.environ.get('ARES_SF_TOOLS', str(Path(__file__).resolve().parents[2] / 'ares_sf' / 'tools')))
from aressf import Bot  # noqa: E402

U, D, L, R, A, B, ST = 1, 2, 4, 8, 16, 32, 128
ROOMS = [(0, s) for s in range(12)] + [(1, s) for s in range(16)] + [(2, s) for s in range(7)] + [(3, s) for s in range(11)]


def rgb(px):
    return np.stack([(px >> 16) & 255, (px >> 8) & 255, px & 255], axis=2).astype(np.uint8)


def room(rom, out, chapter, stage, frames=2400):
    tag = f'c{chapter}s{stage:02d}'
    iolog = out / (tag + '.io')
    report = dict(tag=tag, frozen_max=0, title_at=None)
    with Bot(str(rom), system='Famicom', env={'ARES_FC_IOLOG': str(iolog)}) as bot:
        state = {}
        def run(n, mask=0):
            for _ in range(n):
                state['px'], _ = bot.frame(mask, 0)
        def tap(mask, hold=4, gap=8):
            run(hold, mask); run(gap, 0)
        run(240)
        title = rgb(state['px'])
        tap(ST, 6, 90); run(200)
        for m in (U, U, D, D, L, R, L, R, B, A):
            tap(m, 4, 4)
        run(30)
        tap(D); tap(D); tap(A, 4, 10); tap(D); tap(D); tap(A, 4, 30)   # INVINCIBLE on, then STAGE SELECT
        for _ in range(chapter):
            tap(R, 4, 10)
        tap(D)
        for _ in range(stage):
            tap(R, 4, 6)
        tap(D); tap(A, 4, 0)
        last = None; same = 0
        for f in range(frames):
            phase = (f // 90) % 4
            run(1, (B if f & 2 else 0) | (U if phase == 1 else D if phase == 3 else 0))
            if f % 30 == 0:
                img = rgb(state['px'])
                h = hashlib.md5(img.tobytes()).hexdigest()
                same = same + 30 if h == last else 0
                last = h
                report['frozen_max'] = max(report['frozen_max'], same)
                if report['title_at'] is None and np.mean(np.abs(img.astype(int) - title.astype(int))) < 6:
                    report['title_at'] = f
            if f in (300, frames // 2, frames - 1):
                Image.fromarray(rgb(state['px'])).save(out / f'{tag}_f{f}.png')
    worst = runaway = 0
    for line in open(iolog):
        p = line.split()
        if len(p) == 3 and p[1] == 'v':
            worst = max(worst, int(p[2])); runaway += int(p[2]) > 2500
    iolog.unlink()
    report.update(vram_worst=worst, runaway_frames=runaway,
                  ok=report['frozen_max'] < 600 and report['title_at'] is None and runaway == 0)
    (out / (tag + '.json')).write_text(json.dumps(report))
    return report


def main():
    rom, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    picks = [tuple(map(int, a.split(':'))) for a in sys.argv[3:]] or ROOMS
    bad = 0
    for chapter, stage in picks:
        r = room(rom, out, chapter, stage)
        bad += not r['ok']
        print(json.dumps(r), flush=True)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
