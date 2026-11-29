"""Read the original Nemesis cartridge's $AC melodic request without running its CPU."""
import struct
import numpy as np
from assets import cartridge

PSG_CLOCK = 1789772.5
SAMPLE_RATE = 44100
TICK_RATE = 60
TONE_TABLE = 0x831e
DIRECTORY = 0x8328


def stage_request(rom):
    pointer = struct.unpack_from("<H", rom, 0x3056 + 2)[0]
    column, command = struct.unpack_from("<HB", rom, pointer - 0x4000)
    if (column, command) != (100, 0xac):
        raise ValueError("The selected ROM lacks the opening $AC melodic cue")
    return command


def read_voice(rom, start, ticks):
    # p07:$8000 loop command, $823B decay and release, $8255 melodic events.
    memory = memoryview(rom)[7*8192:9*8192]
    def byte(addr):
        if not 0x8000 <= addr < 0xc000:
            raise ValueError(hex(addr))
        return memory[addr-0x8000]
    def word(addr):
        return byte(addr) | byte(addr+1) << 8
    addr = start
    periods = np.ones(ticks, dtype=int)
    levels = np.zeros(ticks, dtype=int)
    events = []
    loop_count = octave = unit = detune = peak = attack = release = 0
    elapsed = 0
    while elapsed < ticks:
        command = byte(addr)
        if command == 0xff:
            break
        if command == 0xfe:
            limit = byte(addr+1)
            value = (loop_count + 1) & 255
            if value == limit:
                loop_count = 0
                addr += 4
            else:
                loop_count = value if (value-limit) & 128 else value-1
                addr = word(addr+2)
            continue
        if command >> 4 == 13:
            unit = command & 15
            addr += 1
            command = byte(addr)
        if command >= 0xf0:
            peak = (command & 15) + 2
            attack, release = divmod(byte(addr+1), 16)
            addr += 2
            command = byte(addr)
        if command >= 0xe0:
            if command & 8:
                detune = 1
                addr += 1
                continue
            octave = command & 15
            addr += 1
            command = byte(addr)
        note, length = divmod(command, 16)
        if note > 12:
            raise ValueError(("Unrecognized melodic event", hex(addr)))
        duration = (unit * (length+1)) & 255 or 256
        frequency_divisor = (byte(TONE_TABLE+note) << octave) + detune
        volume = peak if note != 12 else 0
        counter = (duration + attack) & 255
        stop = min(elapsed+duration, ticks)
        periods[elapsed:stop] = max(1, frequency_divisor)
        for t in range(elapsed, stop):
            if t > elapsed:
                remaining = duration-(t-elapsed)
                counter = (counter-1) & 255
                if counter != remaining:
                    counter = (counter-1) & 255
                    volume = max(0,volume-1)
                elif release >= counter:
                    volume = max(0,volume-1)
            levels[t] = volume
        if note != 12:
            events.append((elapsed, stop, frequency_divisor, addr))
        addr += 1
        elapsed = stop
    return periods, levels, events


def render():
    row, rom = cartridge("MSX", "gradius")
    command = stage_request(rom)
    start = 7*8192 + DIRECTORY-0x8000 + 2*(command&127)
    pointers = struct.unpack_from("<3H", rom, start)
    # 512 ticks of introduction, two 1024-tick rounds, then a short fade on the repeat.
    ticks = 512 + 2*1024 + 90
    tick_samples = SAMPLE_RATE // TICK_RATE
    ratio = 4  # integrate the square wave before reducing to the delivery rate
    phase_index = np.repeat(np.arange(ticks), tick_samples*ratio)
    mixed = np.zeros(ticks*tick_samples, dtype=np.float64)
    counts = []
    for pointer in pointers:
        periods, levels, events = read_voice(rom, pointer, ticks)
        if len(events) < 40 or np.count_nonzero(levels) < 400 or max(levels) > 15:
            raise ValueError(("Invalid PSG channel", hex(pointer)))
        counts.append(len(events))
        gains = np.where(levels > 0, 10.0**((levels-15)*1.5/10), 0)
        increment = PSG_CLOCK/(16*SAMPLE_RATE*ratio*periods)
        phase = np.cumsum(increment[phase_index]) % 1
        wave = np.where(phase < .5, 1., -1.) * gains[phase_index]
        mixed += wave.reshape(-1,ratio).mean(axis=1)
    mixed[-90*tick_samples:] *= np.linspace(1,0,90*tick_samples)
    mixed *= .82/max(abs(mixed))
    return SAMPLE_RATE, np.rint(mixed*32767).astype("<i2"), row["sha256"], counts
