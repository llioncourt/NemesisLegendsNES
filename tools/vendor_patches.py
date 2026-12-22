"""Fixes to pinned third-party tools that the VRC7 build depends on.

vendor/ is not versioned. tools/bootstrap.py installs the pinned upstream
archives and then calls apply(); Jogo/src/assets.py calls check() so a
build on an unpatched tree stops with a clear message instead of a wrong
picture check far later.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# antxiko/Nemesis-disassembly b14ff48: recorre_las_fichas read the 0x433F mirror
# records with the wrong layout. The cartridge routine at 0x4348 takes
# source char, destination char, thirds and count; BIOS LDIRMV copies the
# whole block before any destination is written.
GRAFICOS_OLD = 'def recorre_las_fichas(rom, vram, tabla, fase, vertical, reparto):\n    """recorre_las_fichas (0x433F): la lista de espejos que le toca a la fase."""\n    banco = banco_de(tabla, reparto)\n    ix = lee_palabra(rom, banco, tabla + 2 * fase)\n    banco_ix = banco_de(ix, reparto)\n    while True:\n        cuantos = lee(rom, banco_ix, ix)\n        if cuantos == 0:\n            return\n        origen = lee(rom, banco_ix, ix + 1) | (lee(rom, banco_ix, ix + 2) << 8)\n        caracter = lee(rom, banco_ix, ix + 3)\n        for n in range(cuantos):\n            de = (origen + n) * 8\n            a = (caracter + n) * 8\n            for tabla_v in (PATRONES, COLORES):\n                ocho = [vram[(tabla_v + de + i) & 0x3FFF] for i in range(8)]\n                ocho = voltea_bytes(ocho) if vertical else voltea_bits(ocho)\n                for i, b in enumerate(ocho):\n                    vram[(tabla_v + a + i) & 0x3FFF] = b\n'
GRAFICOS_NEW = 'def recorre_las_fichas(rom, vram, tabla, fase, vertical, reparto):\n    """Registros de 0x4348: carácter origen, destino, tercios y cantidad."""\n    ix = lee_palabra(rom, banco_de(tabla, reparto), tabla + 2 * fase)\n    banco = banco_de(ix, reparto)\n    while lee(rom, banco, ix):\n        origen, destino, flags, cantidad = (lee(rom, banco, ix + i) for i in range(4))\n        tercio_origen = 0 if flags & 4 else 1 if flags & 2 else 2\n        for capa in (PATRONES, COLORES):\n            src = capa + 0x800 * tercio_origen + 8 * origen\n            # BIOS LDIRMV copia el bloque completo antes de escribir los destinos.\n            bloque = bytes(vram[src:src + 8 * cantidad])\n            if vertical:\n                bloque = b"".join(bloque[i:i + 8][::-1] for i in range(0, len(bloque), 8))\n            elif capa == PATRONES:\n                bloque = bytes(voltea_bits(bloque))\n            for tercio in range(3):\n                if flags & (32 >> tercio):\n                    dest = capa + 0x800 * tercio + 8 * destino\n                    vram[dest:dest + len(bloque)] = bloque\n'

PATCHES = (("vendor/msx-gradius/tools/graficos.py", GRAFICOS_OLD, GRAFICOS_NEW),)


def apply(root=ROOT):
    for rel, old, new in PATCHES:
        path = Path(root) / rel
        text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
        if new in text:
            continue
        if text.count(old) != 1:
            raise ValueError(("Vendor patch does not apply", rel))
        path.write_text(text.replace(old, new), encoding="utf-8")


def check(root=ROOT):
    for rel, _old, new in PATCHES:
        path = Path(root) / rel
        if not path.exists() or new not in path.read_text(encoding="utf-8").replace("\r\n", "\n"):
            raise RuntimeError(f"{rel} is missing the local fix: run tools/bootstrap.py or tools/vendor_patches.py")


if __name__ == "__main__":
    apply()
    check()
    print("vendor patches applied")
