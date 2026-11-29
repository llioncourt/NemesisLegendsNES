"""Catálogo estático. Todos os offsets de arquivo começam em zero, incluindo o cabeçalho iNES."""
import io
import json
from common import ROOT, base, corpus_ativo as corpus, dump, read, rel, sha, write
from PIL import Image


class AssetBook:
    def __init__(self, row, section):
        self.row = row
        self.raw = (ROOT / row["rom"]).read_bytes()
        if sha(self.raw) != row["sha256"]:
            raise ValueError("O cartucho diverge do manifesto " + row["id"])
        self.root = base(row) / "AssetsROM" / row["id"]
        self.section = section
        self.items = []

    def add(self, category, slug, label, data, source, *, role="", group="", detail=None, extension=""):
        if isinstance(data, Image.Image):
            buf = io.BytesIO()
            data.save(buf, format="PNG")
            content, ext = buf.getvalue(), "png"
        elif isinstance(data, bytes):
            content, ext = data, extension or "bin"
        elif isinstance(data, str):
            content, ext = data.encode("utf-8"), extension or "txt"
        else:
            content = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            ext = "json"
        path = self.root / category / (slug + "." + ext)
        write(path, content)
        item = dict(id=f"{self.row['id']}/{category}/{slug}", rom=self.row["id"], category=category,
                    name=label, file=rel(path), sha256=sha(content), source=source, role=role, group=group)
        if detail is not None:
            item["details"] = detail
        self.items.append(item)
        return item

    def finish(self):
        dump(self.root / ("index-" + self.section + ".json"),
             {"rom": self.row["rom"], "sha256": self.row["sha256"], "assets": self.items})
        print(self.row["name"], self.section, len(self.items), flush=True)


def signed(value):
    return value - 256 if value > 127 else value


def tms_pose(parts, palette):
    # Prioridade do menor índice da SAT. Cor zero não cobre o sprite de trás.
    left = min(x for x,y,pattern,colour in parts)
    top = min(y for x,y,pattern,colour in parts)
    right = max(x+16 for x,y,pattern,colour in parts)
    bottom = max(y+16 for x,y,pattern,colour in parts)
    image = Image.new("RGBA", (right-left, bottom-top))
    pixels = image.load()
    for x, y, pattern, colour in reversed(parts):
        if not colour & 15:
            continue
        ink = tuple(palette[colour&15]) + (255,)
        for j in range(16):
            for i in range(16):
                if pattern[16*(i//8)+j] & (128 >> (i%8)):
                    pixels[x-left+i, y-top+j] = ink
    return image


def sprite16(vram, index):
    start = 0x1800 + 8*(index & 252)
    return vram[start:start+32]


def msx_source(bank, address, size, extra=""):
    return {"bank":bank, "cpu":address, "file_offset":8192*bank+(address&8191), "length":size,
            **({"graphics":extra} if extra else {})}

