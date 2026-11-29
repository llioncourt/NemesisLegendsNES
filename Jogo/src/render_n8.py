"""Render the N8 cartridge score with the NTSC 2A03 and VRC7 audio cores."""
import ctypes as ct
from hashlib import sha256
import json
import struct

import numpy as np

from assets import BASE, GAME
from kgc_music import DIGEST

RATE = 44100
BANK = 8192
FADE_FRAMES = 90


def prg(rom, bank, address, length):
    offset = address % BANK
    if bank < 0 or bank >= 2 * rom[4] or offset + length > BANK:
        raise ValueError(("PRG bank range", bank, address, length))
    start = 16 + bank * BANK + offset
    return rom[start:start + length]


def opening_score():
    folder = GAME / "build"
    rom = (folder / "Nemesis_Legends_VRC7_N8.nes").read_bytes()
    report = json.loads((folder / "verificacao.json").read_bytes())
    digest = sha256(rom).hexdigest()
    if (rom[:4] != b"NES\x1a" or (rom[6] >> 4 | (rom[7] & 0xf0)) != 85
            or rom[6] & 4 or digest != report["n8_ines1_sha256"]):
        raise ValueError("Expected the verified mapper 85 N8 cartridge")
    tables = {name: prg(rom, t["bank"], t["address"], t["count"])
              for name, t in report["native_audio_tables"].items()}
    track, = [item for item in report["nemesis_sccplus"] if item["request"] == 0x2c]
    lanes = sorted(track["lanes"], key=lambda item: item["lane"])
    if track["source_sha256"] != DIGEST or [s["lane"] for s in lanes] != [0, 1, 4, 5, 6, 7]:
        raise ValueError("Unexpected SCC+ opening arrangement")
    periods = {s["ticks"] - s["loop_tick"] for s in lanes}
    if len(periods) != 1:
        raise ValueError("The opening parts no longer share a loop period")
    excerpt = min(s["loop_tick"] for s in lanes) + 2 * periods.pop() + FADE_FRAMES
    schedule = [[] for _ in range(excerpt)]
    for lane in lanes:
        base = lane["address"]
        score = prg(rom, lane["bank"], base, lane["length"])
        if sha256(score).hexdigest() != lane["native_sha256"] or score[-3] != 0:
            raise ValueError(("Invalid score stream", lane["lane"]))
        events = list(struct.iter_unpack("4B", score[:-3]))
        repeat = int.from_bytes(score[-2:], "little") - base
        if repeat % 4 or not 0 <= repeat < len(score) - 3:
            raise ValueError(("Loop is not an event address", lane["lane"]))
        repeat //= 4
        durations = [event[0] for event in events]
        if (0 in durations or sum(durations) != lane["ticks"]
                or sum(durations[:repeat]) != lane["loop_tick"]):
            raise ValueError(("Invalid lane timing", lane["lane"]))
        tick = cursor = 0
        while tick < excerpt:
            duration, pitch, patch, noise = events[cursor]
            if pitch > 127 and pitch != 255:
                raise ValueError(("Pitch out of range", pitch))
            schedule[tick].append((lane["lane"], pitch, patch, noise))
            tick += duration
            cursor += 1
            if cursor == len(events):
                cursor = repeat
    return tables, schedule, digest


class CartridgeAudio:
    """Audio register interface. No CPU, PPU, game playback or sample tracks."""
    def __init__(self, apu_gain, fm_gain):
        path = BASE / "vendor/nessndemu/NesSndEmu.dll"
        lock = json.loads(path.with_name("SOURCE.json").read_bytes())
        if sha256(path.read_bytes()).hexdigest() != lock["sha256"]:
            raise ValueError("NesSndEmu binary checksum")
        self.dll = ct.WinDLL(str(path))
        integer = ct.c_int
        sample_ptr = ct.POINTER(ct.c_int16)
        signatures = {
            "Init": (integer, [integer] * 6 + [ct.c_void_p]),
            "Reset": (None, [integer]),
            "SetExpansionVolume": (None, [integer, integer, ct.c_double]),
            "WriteRegister": (None, [integer, ct.c_uint, integer]),
            "SkipCycles": (integer, [integer, integer]),
            "EndFrame": (None, [integer]),
            "SamplesAvailable": (integer, [integer]),
            "ReadSamples": (integer, [integer, sample_ptr, integer]),
        }
        for name, (result, args) in signatures.items():
            function = getattr(self.dll, "NesApu" + name)
            function.argtypes = args
            function.restype = result
        self.index = 0
        # The library requires a DPCM reader even when the compiled song disables DPCM.
        self.dmc_reader = ct.CFUNCTYPE(integer, ct.c_void_p, ct.c_uint)(lambda context, addr: 0)
        if self.dll.NesApuInit(self.index, RATE, 20, 0, 0, 2, self.dmc_reader) != 0:
            raise RuntimeError("NTSC APU/VRC7 initialization")
        self.dll.NesApuReset(self.index)
        self.dll.NesApuSetExpansionVolume(self.index, 0, apu_gain)
        self.dll.NesApuSetExpansionVolume(self.index, 2, fm_gain)
        self.buffer = (ct.c_int16 * 1024)()

    def write(self, address, value):
        self.dll.NesApuWriteRegister(self.index, address, value)

    def fm(self, register, value):
        # Address/data spacing and post-data delay from chapter_music.asm.
        self.write(0x9010, register)
        self.dll.NesApuSkipCycles(self.index, 10)
        self.write(0x9030, value)
        self.dll.NesApuSkipCycles(self.index, 63)

    def initialize_song(self, presets):
        for addr, value in ((0x4017, 0x40), (0x4001, 0x7f), (0x4005, 0x7f),
                            (0xe000, 0xc0), (0xe000, 0x80), (0x4015, 0),
                            (0x400c, 0), (0x4015, 15)):
            self.write(addr, value)
        for voice, preset in enumerate(presets):
            self.fm(0x30 + voice, preset)

    def attack(self, tables, lane, pitch, patch, noise):
        if lane >= 3:
            voice = lane - 3
            self.fm(0x30 + voice, patch)
            self.fm(0x20 + voice, 0)
            if pitch != 255:
                self.fm(0x10 + voice, tables["fm_low"][pitch])
                self.fm(0x20 + voice, tables["fm_high"][pitch])
            return
        level = 15 - (patch & 15)
        if lane == 0:
            if noise & 128:
                self.write(0x400e, noise & 15)
                self.write(0x400f, 8)
                self.write(0x400c, 0x30 | level)
            else:
                self.write(0x400c, 0x30)
        control = (0xb0, 0x70)[lane]
        addr = 0x4000 + 4 * lane
        self.write(addr, control | (level if pitch != 255 else 0))
        if pitch != 255:
            self.write(addr + 2, tables["pulse_lo"][pitch])
            self.write(addr + 3, tables["pulse_hi"][pitch])

    def samples(self):
        self.dll.NesApuEndFrame(self.index)
        n = self.dll.NesApuSamplesAvailable(self.index)
        if not 0 < n <= len(self.buffer) or self.dll.NesApuReadSamples(self.index, self.buffer, n) != n:
            raise RuntimeError(("NTSC frame sample count", n))
        return np.ctypeslib.as_array(self.buffer)[:n].copy()


def render_n8(apu_gain=0.65, fm_gain=0.65):
    tables, schedule, digest = opening_score()
    chip = CartridgeAudio(apu_gain, fm_gain)
    chip.initialize_song(tables["fm_presets"])
    frames = []
    for events in schedule:
        for event in events:
            chip.attack(tables, *event)
        frames.append(chip.samples())
    wave = np.concatenate(frames).astype(float)
    if not 0 < np.max(np.abs(wave)) < 32767:
        raise ValueError("Silent or clipped hardware mix")
    fade = sum(map(len, frames[-FADE_FRAMES:]))
    wave[-fade:] *= np.linspace(1., 0., fade)
    wave *= 0.81 * 32767 / np.max(np.abs(wave))
    return RATE, np.rint(wave).astype("<i2"), digest
