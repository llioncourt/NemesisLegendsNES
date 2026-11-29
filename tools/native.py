"""Congela binários auxiliares já disponíveis na máquina de preparação."""
import shutil
from common import *
def main():
    lock=ROOT/"config/native.lock.json"
    previous={x["file"]:x for x in read(lock)} if lock.exists() else {}
    rows=[]
    for name,source in (("ffmpeg/ffmpeg.exe",shutil.which("ffmpeg")),("nestopia/nestopia_libretro.dll","C:/Emulators/RetroArch-Win64/cores/nestopia_libretro.dll")):
        target=ROOT/"vendor"/name
        if not target.exists():
            target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
        h=file_sha(target)
        if name in previous and previous[name]["sha256"]!=h:raise ValueError(name)
        rows.append({"file":name,"sha256":h,"source_at_preparation":str(source),"size":target.stat().st_size})
    dump(lock,rows)
if __name__=="__main__":main()
