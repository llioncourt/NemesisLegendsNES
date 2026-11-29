import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
PY = ROOT / "vendor" / "python" / "python.exe"
FOLDERS = """ROMs Metadata Graphics/Sprites Graphics/Animations Graphics/Tiles Graphics/Backgrounds Graphics/Palettes Graphics/UI Entities/Player Entities/Enemies Entities/Bosses Entities/Weapons Entities/Projectiles Entities/PowerUps Stages/Maps Stages/Events Stages/Spawns Stages/Collision Audio/Original Audio/Rendered Audio/MIDI Audio/Instruments Audio/SFX Text/Original Text/Translations Mechanics HiddenContent ReverseEngineering Documentation Validation Manifest""".split()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def file_sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = value if isinstance(value,bytes) else value.encode("utf-8")
    if path.exists() and path.stat().st_size==len(data) and file_sha(path)==sha(data):
        return
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False,suffix=".part") as f:
        temp=Path(f.name)
        f.write(data)
    os.replace(temp,path)

def dump(path, obj):
    write(path,json.dumps(obj,ensure_ascii=False,indent=1)+"\n")

def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))

def rel(path):
    return Path(path).relative_to(ROOT).as_posix()

def base(row):
    return ROOT / ("Base"+row["platform"])

def corpus():
    """Inventário de origem utilizado nas comparações históricas entre revisões."""
    regional = ROOT / "config" / "corpus-regional.json"
    return read(regional) if regional.is_file() else corpus_ativo()

def corpus_ativo():
    return read(ROOT / "config" / "corpus.json")

def launch(args, cwd=None, env=None, timeout=240, log=None):
    flags=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0
    run=subprocess.run([str(x) for x in args],cwd=cwd or ROOT,env=env,stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT,creationflags=flags,timeout=timeout)
    if log:
        write(log,run.stdout)
    if run.returncode:
        raise RuntimeError(f"{args[0]} ({run.returncode}) "+run.stdout[-1600:].decode("utf-8",errors="replace"))
    return run.stdout
