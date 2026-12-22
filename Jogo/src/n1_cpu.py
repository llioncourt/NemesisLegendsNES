"""A small 6502 interpreter over the finished VRC7 image, for the audits.

It runs routines straight from the PRG of the iNES file (bank 3 at $8000,
bank 4 at $A000, the bank last written to $9000 at $C000, the last bank at
$E000), with the 2 KiB of internal RAM and the 8 KiB of cartridge RAM. Only
the official opcodes are decoded and the binary mode of ADC/SBC (the 2A03 has
no decimal mode). Cycle counts include the page-crossing penalties, so an
audit can also compare the cost of two versions of a routine.
"""

FLAG_C, FLAG_Z, FLAG_I, FLAG_D, FLAG_B, FLAG_V, FLAG_N = 1, 2, 4, 8, 16, 64, 128

# opcode -> (mnemonic, addressing mode, base cycles)
_TABLE = {}
for _name, _codes in {
    "ADC": {0x69: "imm", 0x65: "zp", 0x75: "zpx", 0x6d: "abs", 0x7d: "abx", 0x79: "aby", 0x61: "izx", 0x71: "izy"},
    "AND": {0x29: "imm", 0x25: "zp", 0x35: "zpx", 0x2d: "abs", 0x3d: "abx", 0x39: "aby", 0x21: "izx", 0x31: "izy"},
    "ASL": {0x0a: "acc", 0x06: "zp", 0x16: "zpx", 0x0e: "abs", 0x1e: "abx"},
    "BIT": {0x24: "zp", 0x2c: "abs"},
    "CMP": {0xc9: "imm", 0xc5: "zp", 0xd5: "zpx", 0xcd: "abs", 0xdd: "abx", 0xd9: "aby", 0xc1: "izx", 0xd1: "izy"},
    "CPX": {0xe0: "imm", 0xe4: "zp", 0xec: "abs"},
    "CPY": {0xc0: "imm", 0xc4: "zp", 0xcc: "abs"},
    "DEC": {0xc6: "zp", 0xd6: "zpx", 0xce: "abs", 0xde: "abx"},
    "EOR": {0x49: "imm", 0x45: "zp", 0x55: "zpx", 0x4d: "abs", 0x5d: "abx", 0x59: "aby", 0x41: "izx", 0x51: "izy"},
    "INC": {0xe6: "zp", 0xf6: "zpx", 0xee: "abs", 0xfe: "abx"},
    "JMP": {0x4c: "abs", 0x6c: "ind"},
    "JSR": {0x20: "abs"},
    "LDA": {0xa9: "imm", 0xa5: "zp", 0xb5: "zpx", 0xad: "abs", 0xbd: "abx", 0xb9: "aby", 0xa1: "izx", 0xb1: "izy"},
    "LDX": {0xa2: "imm", 0xa6: "zp", 0xb6: "zpy", 0xae: "abs", 0xbe: "aby"},
    "LDY": {0xa0: "imm", 0xa4: "zp", 0xb4: "zpx", 0xac: "abs", 0xbc: "abx"},
    "LSR": {0x4a: "acc", 0x46: "zp", 0x56: "zpx", 0x4e: "abs", 0x5e: "abx"},
    "ORA": {0x09: "imm", 0x05: "zp", 0x15: "zpx", 0x0d: "abs", 0x1d: "abx", 0x19: "aby", 0x01: "izx", 0x11: "izy"},
    "ROL": {0x2a: "acc", 0x26: "zp", 0x36: "zpx", 0x2e: "abs", 0x3e: "abx"},
    "ROR": {0x6a: "acc", 0x66: "zp", 0x76: "zpx", 0x6e: "abs", 0x7e: "abx"},
    "SBC": {0xe9: "imm", 0xe5: "zp", 0xf5: "zpx", 0xed: "abs", 0xfd: "abx", 0xf9: "aby", 0xe1: "izx", 0xf1: "izy"},
    "STA": {0x85: "zp", 0x95: "zpx", 0x8d: "abs", 0x9d: "abx", 0x99: "aby", 0x81: "izx", 0x91: "izy"},
    "STX": {0x86: "zp", 0x96: "zpy", 0x8e: "abs"},
    "STY": {0x84: "zp", 0x94: "zpx", 0x8c: "abs"},
}.items():
    for _code, _mode in _codes.items():
        _TABLE[_code] = (_name, _mode)
for _code, _name in {0x00: "BRK", 0x18: "CLC", 0x38: "SEC", 0x58: "CLI", 0x78: "SEI", 0xb8: "CLV", 0xd8: "CLD",
                     0xf8: "SED", 0xaa: "TAX", 0xa8: "TAY", 0x8a: "TXA", 0x98: "TYA", 0xba: "TSX", 0x9a: "TXS",
                     0xe8: "INX", 0xc8: "INY", 0xca: "DEX", 0x88: "DEY", 0xea: "NOP", 0x48: "PHA", 0x68: "PLA",
                     0x08: "PHP", 0x28: "PLP", 0x60: "RTS", 0x40: "RTI"}.items():
    _TABLE[_code] = (_name, "imp")
for _code, _name in {0x10: "BPL", 0x30: "BMI", 0x50: "BVC", 0x70: "BVS", 0x90: "BCC", 0xb0: "BCS",
                     0xd0: "BNE", 0xf0: "BEQ"}.items():
    _TABLE[_code] = (_name, "rel")

_BASE = {"imm": 2, "zp": 3, "zpx": 4, "zpy": 4, "abs": 4, "abx": 4, "aby": 4, "izx": 6, "izy": 5,
         "acc": 2, "imp": 2, "rel": 2, "ind": 5}
_RMW = {"ASL", "LSR", "ROL", "ROR", "INC", "DEC"}
_STORE = {"STA", "STX", "STY"}


class Cpu:
    def __init__(self, rom, bank_c000=None):
        banks = rom[4]*2
        self.prg = rom[16:16 + banks*8192]
        self.last = banks - 1
        self.ram = bytearray(0x800)
        self.wram = bytearray(0x2000)
        self.bank = bank_c000 if bank_c000 is not None else 0
        self.a = self.x = self.y = 0
        self.sp = 0xfd
        self.p = 0x24
        self.cycles = 0
        self.writes = []

    # Memory -----------------------------------------------------------------
    def rom_bank(self, address):
        top = address & 0xe000
        if top == 0x8000:
            return 3
        if top == 0xa000:
            return 4
        if top == 0xc000:
            return self.bank
        return self.last

    def read(self, address):
        address &= 0xffff
        if address < 0x2000:
            return self.ram[address & 0x7ff]
        if 0x6000 <= address < 0x8000:
            return self.wram[address - 0x6000]
        if address >= 0x8000:
            return self.prg[self.rom_bank(address)*8192 + (address & 8191)]
        return 0

    def write(self, address, value):
        address &= 0xffff
        value &= 255
        self.writes.append((address, value))
        if address < 0x2000:
            self.ram[address & 0x7ff] = value
        elif 0x6000 <= address < 0x8000:
            self.wram[address - 0x6000] = value
        elif address == 0x9000:
            self.bank = value & 63

    def peek(self, address, n=1):
        return bytes(self.read(address + i) for i in range(n))

    def poke(self, address, data):
        for i, v in enumerate(data if isinstance(data, (bytes, bytearray, list)) else [data]):
            if address + i < 0x2000:
                self.ram[(address + i) & 0x7ff] = v & 255
            else:
                self.wram[address + i - 0x6000] = v & 255

    # Flags and stack --------------------------------------------------------
    def setnz(self, v):
        v &= 255
        self.p = (self.p & ~(FLAG_Z | FLAG_N)) | (FLAG_Z if v == 0 else 0) | (v & FLAG_N)
        return v

    def flag(self, mask, on):
        self.p = (self.p | mask) if on else (self.p & ~mask)

    def push(self, v):
        self.ram[0x100 + self.sp] = v & 255
        self.sp = (self.sp - 1) & 255

    def pull(self):
        self.sp = (self.sp + 1) & 255
        return self.ram[0x100 + self.sp]

    # Execution --------------------------------------------------------------
    def operand(self, mode):
        pc = self.pc
        if mode in ("imp", "acc"):
            return None, False
        if mode == "imm":
            self.pc += 1
            return pc, False
        if mode == "rel":
            self.pc += 1
            return pc, False
        if mode in ("zp", "zpx", "zpy"):
            base = self.read(pc)
            self.pc += 1
            off = self.x if mode == "zpx" else self.y if mode == "zpy" else 0
            return (base + off) & 255, False
        if mode in ("abs", "abx", "aby"):
            base = self.read(pc) | self.read(pc + 1) << 8
            self.pc += 2
            off = self.x if mode == "abx" else self.y if mode == "aby" else 0
            addr = (base + off) & 0xffff
            return addr, (base & 0xff00) != (addr & 0xff00)
        if mode == "ind":
            ptr = self.read(pc) | self.read(pc + 1) << 8
            self.pc += 2
            return self.read(ptr) | self.read((ptr & 0xff00) | ((ptr + 1) & 255)) << 8, False
        if mode == "izx":
            zp = (self.read(pc) + self.x) & 255
            self.pc += 1
            return self.read(zp) | self.read((zp + 1) & 255) << 8, False
        if mode == "izy":
            zp = self.read(pc)
            self.pc += 1
            base = self.read(zp) | self.read((zp + 1) & 255) << 8
            addr = (base + self.y) & 0xffff
            return addr, (base & 0xff00) != (addr & 0xff00)
        raise ValueError(mode)

    def adc(self, v):
        n = self.a + v + (self.p & FLAG_C)
        self.flag(FLAG_V, (~(self.a ^ v) & (self.a ^ n)) & 0x80)
        self.flag(FLAG_C, n > 255)
        self.a = self.setnz(n)

    def compare(self, reg, v):
        self.flag(FLAG_C, reg >= v)
        self.setnz(reg - v)

    def step(self):
        start = self.pc
        code = self.read(self.pc)
        self.pc += 1
        if code not in _TABLE:
            raise ValueError(("Unsupported 6502 opcode", hex(code), hex(start)))
        name, mode = _TABLE[code]
        addr, crossed = self.operand(mode)
        cycles = _BASE[mode]
        if name in _RMW and mode != "acc":
            cycles = {"zp": 5, "zpx": 6, "abs": 6, "abx": 7}[mode]
        elif name in _STORE:
            cycles = {"zp": 3, "zpx": 4, "zpy": 4, "abs": 4, "abx": 5, "aby": 5, "izx": 6, "izy": 6}[mode]
        elif crossed and mode in ("abx", "aby", "izy"):
            cycles += 1
        value = lambda: self.read(addr)
        if name == "LDA": self.a = self.setnz(value())
        elif name == "LDX": self.x = self.setnz(value())
        elif name == "LDY": self.y = self.setnz(value())
        elif name == "STA": self.write(addr, self.a)
        elif name == "STX": self.write(addr, self.x)
        elif name == "STY": self.write(addr, self.y)
        elif name == "ADC": self.adc(value())
        elif name == "SBC": self.adc(value() ^ 255)
        elif name == "AND": self.a = self.setnz(self.a & value())
        elif name == "ORA": self.a = self.setnz(self.a | value())
        elif name == "EOR": self.a = self.setnz(self.a ^ value())
        elif name == "CMP": self.compare(self.a, value())
        elif name == "CPX": self.compare(self.x, value())
        elif name == "CPY": self.compare(self.y, value())
        elif name == "BIT":
            v = value()
            self.flag(FLAG_Z, (self.a & v) == 0)
            self.flag(FLAG_N, v & 0x80)
            self.flag(FLAG_V, v & 0x40)
        elif name in ("ASL", "LSR", "ROL", "ROR"):
            v = self.a if mode == "acc" else value()
            carry = self.p & FLAG_C
            if name == "ASL": out, c = v << 1, v & 0x80
            elif name == "LSR": out, c = v >> 1, v & 1
            elif name == "ROL": out, c = (v << 1) | carry, v & 0x80
            else: out, c = (v >> 1) | (carry << 7), v & 1
            self.flag(FLAG_C, c)
            out = self.setnz(out)
            if mode == "acc":
                self.a = out
            else:
                self.write(addr, out)
        elif name in ("INC", "DEC"):
            self.write(addr, self.setnz(value() + (1 if name == "INC" else -1)))
        elif name == "INX": self.x = self.setnz(self.x + 1)
        elif name == "INY": self.y = self.setnz(self.y + 1)
        elif name == "DEX": self.x = self.setnz(self.x - 1)
        elif name == "DEY": self.y = self.setnz(self.y - 1)
        elif name == "TAX": self.x = self.setnz(self.a)
        elif name == "TAY": self.y = self.setnz(self.a)
        elif name == "TXA": self.a = self.setnz(self.x)
        elif name == "TYA": self.a = self.setnz(self.y)
        elif name == "TSX": self.x = self.setnz(self.sp)
        elif name == "TXS": self.sp = self.x
        elif name == "CLC": self.flag(FLAG_C, 0)
        elif name == "SEC": self.flag(FLAG_C, 1)
        elif name == "CLI": self.flag(FLAG_I, 0)
        elif name == "SEI": self.flag(FLAG_I, 1)
        elif name == "CLV": self.flag(FLAG_V, 0)
        elif name == "CLD": self.flag(FLAG_D, 0)
        elif name == "SED": self.flag(FLAG_D, 1)
        elif name == "NOP": pass
        elif name == "PHA": self.push(self.a); cycles = 3
        elif name == "PHP": self.push(self.p | 0x30); cycles = 3
        elif name == "PLA": self.a = self.setnz(self.pull()); cycles = 4
        elif name == "PLP": self.p = (self.pull() & ~FLAG_B) | 0x20; cycles = 4
        elif name == "JMP": self.pc = addr; cycles = 3 if mode == "abs" else 5
        elif name == "JSR":
            ret = (self.pc - 1) & 0xffff
            self.push(ret >> 8)
            self.push(ret)
            self.pc = addr
            cycles = 6
        elif name == "RTS":
            self.pc = ((self.pull() | self.pull() << 8) + 1) & 0xffff
            cycles = 6
        elif name in ("BPL", "BMI", "BVC", "BVS", "BCC", "BCS", "BNE", "BEQ"):
            mask = {"BPL": FLAG_N, "BMI": FLAG_N, "BVC": FLAG_V, "BVS": FLAG_V, "BCC": FLAG_C, "BCS": FLAG_C,
                    "BNE": FLAG_Z, "BEQ": FLAG_Z}[name]
            want = name in ("BMI", "BVS", "BCS", "BEQ")
            if bool(self.p & mask) == want:
                off = self.read(addr)
                dest = (self.pc + (off - 256 if off & 0x80 else off)) & 0xffff
                cycles += 1 + ((dest & 0xff00) != (self.pc & 0xff00))
                self.pc = dest
        else:
            raise ValueError(("Unsupported 6502 instruction", name, hex(start)))
        self.cycles += cycles

    def call(self, address, limit=200000):
        """Run a subroutine until its RTS returns here; return the cycles used."""
        self.pc = 0xfff0
        self.push(0xff)
        self.push(0xef)          # RTS lands on $FFF0
        self.pc = address
        begin = self.cycles
        for _ in range(limit):
            if self.pc == 0xfff0:
                return self.cycles - begin
            self.step()
        raise ValueError(("Routine did not return", hex(address)))
