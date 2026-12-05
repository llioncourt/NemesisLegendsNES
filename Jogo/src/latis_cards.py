"""Salamander's operation orders. All glyphs, line breaks and screen positions come from RC-758."""
from PIL import Image
from assets import cartridge


class Orders:
    def __init__(self):
        self.source, self.rom = cartridge("MSX", "salamander")
        self.font = bytearray(2048)
        for pc in (0xb8d7, 0xb8e3):
            src = self.operand(11, pc, 0x11)
            dst = self.operand(11, pc + 3, 0x21) & 2047
            count = self.operand(11, pc + 6, 1)
            self.font[dst:dst + count] = self.read(11, src, count)
        self.hold = self.operand(10, 0x890c, 0x11)

    def read(self, bank, address, count):
        start = 8192 * bank + (address & 8191)
        if (address & 8191) + count > 8192:
            raise ValueError(("Operation order crosses bank", bank, address))
        return self.rom[start:start + count]

    def word(self, bank, address):
        return int.from_bytes(self.read(bank, address, 2), "little")

    def operand(self, bank, pc, opcode):
        if self.read(bank, pc, 1) != bytes([opcode]):
            raise ValueError(("Operation order operand", bank, pc))
        return self.word(bank, pc + 1)

    def lines(self, names, bank, packet, dest=None):
        # p00:4CF5 includes an address. p00:4CFD takes it in HL.
        for _ in range(768):
            if dest is None:
                dest = self.word(bank, packet)
                packet += 2
            code = self.read(bank, packet, 1)[0]
            packet += 1
            if code == 255:
                return
            if code == 254:
                dest = None
                continue
            if not 0x3800 <= dest < 0x3b00:
                raise ValueError(("Screen packet", dest))
            names[dest - 0x3800] = code
            dest += 1
        raise ValueError("Unterminated operation order")

    def card(self, stage, japanese=False):
        if stage not in range(1, 8):
            raise ValueError(stage)
        names = bytearray(768)
        table = self.operand(10, 0x8a2c if japanese else 0x8a31, 0x21)
        self.lines(names, 15, self.word(15, table + 2 * stage))
        self.lines(names, 10, self.operand(10, 0x8a3c, 0x11))
        table = self.operand(10, 0x8a44, 0x21)
        self.lines(names, 10, self.word(10, table + 2 * stage), self.operand(10, 0x8a4c, 0x21))
        if 3 <= stage <= 5:
            table = self.operand(10, 0x8a58, 0x21)
            self.lines(names, 10, self.word(10, table + 2 * (stage - 3)), self.operand(10, 0x8a60, 0x21))
            self.lines(names, 10, self.operand(10, 0x8a66, 0x11))
        return bytes(names)

    def opening(self):
        table = self.operand(10, 0x96e6, 0x21)
        count = self.read(10, 0x96c4, 1)[0]
        result = []
        for i in range(count):
            names = bytearray(768)
            self.lines(names, 10, self.word(10, table + 2 * i))
            result.append(bytes(names))
        return result

    def brightness(self):
        # p10:9705 compares the old counter before advancing the colour.
        period = 1 + self.read(10, 0x970b, 1)[0]
        count = self.read(10, 0x9714, 1)[0]
        up, down = (self.read(10, self.operand(10, pc, 0x11), count) for pc in (0x9702, 0x974c))
        hold = self.read(10, 0x9698, 1)[0]
        return period, up, down, hold

    def picture(self, names, ink=15):
        surface = Image.new("1", (256, 192))
        tiles = {c: Image.frombytes("1", (8, 8), bytes(self.font[8*c:8*c+8])) for c in set(names)}
        for i, code in enumerate(names):
            if code:
                surface.paste(tiles[code], ((i % 32) * 8, (i // 32) * 8))
        from extract_nemesis_msx import PAL
        return Image.composite(Image.new("RGB", surface.size, PAL[ink]), Image.new("RGB", surface.size), surface)
