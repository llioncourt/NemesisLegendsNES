"""Cada instância inicia sem o CDL de outra execução, mesmo com a mesma ROM."""
from contextlib import contextmanager
import os
import shutil
import tempfile
from common import *

@contextmanager
def executable():
    src=ROOT/"vendor/mesen"
    with tempfile.TemporaryDirectory(prefix="mesen-",dir=ROOT/"cache") as location:
        here=Path(location)
        for filename in ("Mesen.exe","MesenCore.dll","libHarfBuzzSharp.dll","libSkiaSharp.dll","MesenNesDB.txt"):
            try:os.link(src/filename,here/filename)
            except OSError:shutil.copyfile(src/filename,here/filename)
        shutil.copyfile(src/"settings.json",here/"settings.json")
        yield here/"Mesen.exe"
