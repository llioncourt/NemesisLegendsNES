"""Frame-by-frame identity of two ROMs on the ares_smoke inputs.

Each room runs through tools/ares_smoke.py (same inputs, same report and PNGs)
while every frame's picture and audio samples are hashed, the audio is kept
(cCsSS.audio.npy, int16 stereo) and the VRC7 sound register writes of the
I/O log are kept (cCsSS.vrc7.txt: frame, $9010/$9030, value). The reference
run is cached in REFDIR, so a later ROM only needs its own run.

  python tools/ares_same.py REF.nes REFDIR NEW.nes NEWDIR            all 46 rooms
  python tools/ares_same.py REF.nes REFDIR NEW.nes NEWDIR 0:0 2:4    chosen rooms
  python tools/ares_same.py REF.nes REFDIR - - [rooms]               reference only
  python tools/ares_same.py --ticks REF.nes REFDIR NEW.nes NEWDIR [rooms]

NEWDIR/cCsSS.same.json: frames compared, first frame whose picture differs,
first frame whose audio differs, whether the VRC7 write sequence (values in
order, ignoring the beam position) is the same, and the new ROM's smoke report.

--ticks: the same menus, then 2400 flight frames whose pad state follows the
game's own updates (a frame with sprite DMA $4014 is a published update; the
smoke pattern is indexed by updates instead of video frames). A frame that
one ROM loses (no DMA) then shifts time but not content: the comparison is
over the pictures of published updates, and each ROM's lost frames are
counted. NEWDIR/cCsSS.ticks.json holds the result.
"""
import builtins, hashlib, json, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ares_smoke  # noqa: E402


def record(rom, out, chapter, stage):
    """Run one smoke room; keep per-frame digests, the audio and the VRC7 writes."""
    tag = f'c{chapter}s{stage:02d}'
    frames, sound, writes = [], [], []
    original = ares_smoke.Bot

    class Recorder(original):
        def frame(self, mask=0, mask2=None):
            px, audio = original.frame(self, mask, mask2)
            frames.append((hashlib.md5(px.tobytes()).hexdigest()[:16], hashlib.md5(audio.tobytes()).hexdigest()[:16]))
            sound.append(audio.copy())
            return px, audio

    def reading(path, *args, **kw):
        handle = builtins.open(path, *args, **kw)
        if str(path).endswith('.io'):
            lines = handle.read().splitlines()
            handle.close()
            for line in lines:
                p = line.split()
                if len(p) == 6 and p[3] in ('9010', '9030'):
                    writes.append(f'{p[0]} {p[3]} {p[4]}')
            return iter(lines)
        return handle

    ares_smoke.Bot = Recorder
    ares_smoke.open = reading
    try:
        report = ares_smoke.room(Path(rom), Path(out), chapter, stage)
    finally:
        ares_smoke.Bot = original
        del ares_smoke.open
    np.save(Path(out) / (tag + '.audio.npy'), np.concatenate(sound))
    (Path(out) / (tag + '.vrc7.txt')).write_text('\n'.join(writes) + '\n')
    return report, frames


def record_ticks(rom, out, chapter, stage, frames=2400):
    """Menus as in ares_smoke, then flight input indexed by published updates (sprite DMA)."""
    U, D, L, R, A, B, ST = ares_smoke.U, ares_smoke.D, ares_smoke.L, ares_smoke.R, ares_smoke.A, ares_smoke.B, ares_smoke.ST
    tag = f'c{chapter}s{stage:02d}'
    iolog = Path(out) / (tag + '.ticks.io')
    published, lost, count = [], [], [0]
    with ares_smoke.Bot(str(rom), system='Famicom', env={'ARES_FC_IOLOG': str(iolog)}) as bot:
        log = None
        def step(mask):
            nonlocal log
            px, _ = bot.frame(mask, 0)
            count[0] += 1
            if log is None and iolog.exists():
                log = open(iolog)
            dma = False
            if log is not None:
                for line in log.readlines():
                    p = line.split()
                    dma |= len(p) == 6 and p[3] == '4014'
            return px, dma
        def run(n, mask=0):
            for _ in range(n):
                step(mask)
        def tap(mask, hold=4, gap=8):
            run(hold, mask); run(gap, 0)
        run(240)
        tap(ST, 6, 90); run(200)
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
        k = 0
        for f in range(frames):
            phase = (k // 90) % 4
            px, dma = step((B if k & 2 else 0) | (U if phase == 1 else D if phase == 3 else 0))
            if dma:
                published.append(hashlib.md5(px.tobytes()).hexdigest()[:16])
                k += 1
            else:
                lost.append(f)
        if log is not None:
            log.close()
    iolog.unlink(missing_ok=True)
    return published, lost


def main_ticks(args):
    ref, refdir, new, newdir = args[:4]
    refdir, newdir = Path(refdir), Path(newdir)
    refdir.mkdir(parents=True, exist_ok=True); newdir.mkdir(parents=True, exist_ok=True)
    picks = [tuple(map(int, a.split(':'))) for a in args[4:]] or ares_smoke.ROOMS
    sha = {p: hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in (ref, new)}
    for chapter, stage in picks:
        tag = f'c{chapter}s{stage:02d}'
        cache = refdir / (tag + '.ticks.json')
        cached = json.loads(cache.read_text()) if cache.exists() else None
        if not cached or cached['sha256'] != sha[ref]:
            published, lost = record_ticks(ref, refdir, chapter, stage)
            cached = dict(sha256=sha[ref], published=published, lost=lost)
            cache.write_text(json.dumps(cached))
        published, lost = record_ticks(new, newdir, chapter, stage)
        old = cached['published']
        n = min(len(old), len(published))
        first = next((i for i in range(n) if old[i] != published[i]), None)
        result = dict(tag=tag, reference=sha[ref], rom=sha[new], updates_compared=n, first_update_difference=first,
                      updates_different=[i for i in range(n) if old[i] != published[i]][:200],
                      lost_reference=len(cached['lost']), lost_new=len(lost),
                      lost_only_reference=sorted(set(cached['lost'])-set(lost))[:100],
                      lost_only_new=sorted(set(lost)-set(cached['lost']))[:100])
        (newdir / (tag + '.ticks.json')).write_text(json.dumps(result))
        print(json.dumps({k: result[k] for k in ('tag', 'updates_compared', 'first_update_difference', 'lost_reference', 'lost_new')}), flush=True)


def main():
    if sys.argv[1] == '--ticks':
        return main_ticks(sys.argv[2:])
    ref, refdir, new, newdir = sys.argv[1:5]
    refdir = Path(refdir)
    refdir.mkdir(parents=True, exist_ok=True)
    only_ref = new == '-'
    if not only_ref:
        newdir = Path(newdir)
        newdir.mkdir(parents=True, exist_ok=True)
    picks = [tuple(map(int, a.split(':'))) for a in sys.argv[5:]] or ares_smoke.ROOMS
    sha = {p: hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in ((ref,) if only_ref else (ref, new))}
    bad = 0
    for chapter, stage in picks:
        tag = f'c{chapter}s{stage:02d}'
        cache = refdir / (tag + '.frames.json')
        cached = json.loads(cache.read_text()) if cache.exists() else None
        if not cached or cached['sha256'] != sha[ref]:
            report, frames = record(ref, refdir, chapter, stage)
            cached = dict(sha256=sha[ref], report=report, frames=frames)
            cache.write_text(json.dumps(cached))
            if only_ref:
                print(json.dumps(dict(tag=tag, frames=len(frames), smoke_ok=report['ok'])), flush=True)
        if only_ref:
            continue
        report, frames = record(new, newdir, chapter, stage)
        old = cached['frames']
        n = min(len(old), len(frames))
        picture = next((i for i in range(n) if old[i][0] != frames[i][0]), None)
        audio = next((i for i in range(n) if old[i][1] != frames[i][1]), None)
        vrc7 = [line.split()[1:] for line in (refdir / (tag + '.vrc7.txt')).read_text().split('\n') if line]
        vrc7_new = [line.split()[1:] for line in (newdir / (tag + '.vrc7.txt')).read_text().split('\n') if line]
        result = dict(tag=tag, reference=sha[ref], rom=sha[new], frames=n, same_length=len(old) == len(frames),
                      first_picture_difference=picture, first_audio_difference=audio,
                      pictures_different=[i for i in range(n) if old[i][0] != frames[i][0]][:200],
                      audio_frames_different=sum(old[i][1] != frames[i][1] for i in range(n)),
                      vrc7_writes=len(vrc7_new), vrc7_same_sequence=vrc7 == vrc7_new, smoke=report)
        result['identical'] = picture is None and audio is None and result['same_length']
        (newdir / (tag + '.same.json')).write_text(json.dumps(result))
        bad += not report['ok']
        print(json.dumps({k: result[k] for k in ('tag', 'frames', 'first_picture_difference', 'first_audio_difference',
                                                 'vrc7_same_sequence', 'identical')} | {'smoke_ok': report['ok']}), flush=True)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
