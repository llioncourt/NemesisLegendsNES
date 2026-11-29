"""Export the original arrangements and the native NES/VRC7 port. Validate the decoded MP3s."""
import os
from hashlib import sha256
from pathlib import Path
import sys
import subprocess
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from assets import BASE, GAME, cartridge
from kgc_music import DIGEST
from psg_intro import render
from render_kgc import render_kgc
from render_n8 import render_n8

DEST=GAME/"Audio/Beginning Of The History"


def ffmpeg(args, source=None):
    exe=BASE/"vendor/ffmpeg/ffmpeg.exe"
    return subprocess.run([str(exe),"-nostdin","-hide_banner","-v","error",*map(str,args)],
                          input=source,stdout=subprocess.PIPE,check=True).stdout


def pcm(audio,rate):
    raw=ffmpeg(["-i",audio,"-ac","1","-ar",rate,"-f","f32le","pipe:1"])
    return np.frombuffer(raw,"<f4").astype(float)


def export(name,album,inputs,samples,rate,reference,origin):
    path=DEST/(name+".mp3")
    tmp=path.with_suffix(".partial.mp3")
    try:
        ffmpeg(["-y",*inputs,"-map","0:a:0","-codec:a","libmp3lame","-q:a","1",
                "-metadata","title=Beginning Of The History","-metadata","artist=Konami",
                "-metadata","album="+album,"-metadata","comment="+origin,tmp],samples)
        decoded=pcm(tmp,rate)
        if len(decoded)!=len(reference):raise ValueError(("MP3 duration",name))
        seconds=len(decoded)//rate-1
        windows=decoded[:seconds*rate].reshape(-1,rate)
        rms=np.sqrt(np.mean(windows**2,axis=1))
        correlation=float(np.corrcoef(decoded,reference)[0,1])
        chunks=decoded[:seconds*rate].reshape(-1,rate//20)
        audible_ratio=np.mean(np.sqrt(np.mean(chunks*chunks,axis=1))>.016)
        if seconds<28 or rms.min()<.025 or audible_ratio<.95 or np.max(abs(decoded))>1.01 or correlation<.975:
            raise ValueError(("Invalid decoded audio",name,rms.min(),correlation))
        os.replace(tmp,path)
        print(f"{path.name} | {len(decoded)/rate:.2f} s | quietest full second {20*np.log10(rms.min()):.1f} dBFS")
    finally:
        tmp.unlink(missing_ok=True)


def main():
    DEST.mkdir(parents=True,exist_ok=True)
    rate,values,rom,notes=render()
    raw=["-f","s16le","-ar",rate,"-ac","1","-i","pipe:0"]
    export("Beginning Of The History - Nemesis MSX PSG","Nemesis (MSX, PSG)",raw,values.tobytes(),
           rate,values.astype(float)/32768,"MSX melodic request $AC, source SHA256 "+rom)
    row,_=cartridge("NES","gradius")
    master=BASE/"BaseNES/Audio/Rendered"/row["id"]/"comandos/cmd-93.flac"
    if sha256(master.read_bytes()).hexdigest()!='c2fb60d8fbdb07e1fe3b136f95c77288c5b0cb94d105a1a9a2180869c595b5d1':
        raise ValueError('Gradius USA original audio command $93')
    export("Beginning Of The History - Gradius NES EUA","Gradius (NES USA)",["-i",master],None,
           rate,pcm(master,rate),"NES command $93, source SHA256 "+row["sha256"])
    scc_rate,values=render_kgc()
    if scc_rate!=rate:raise ValueError("Unexpected SCC+ sample rate")
    export("Beginning Of The History - Nemesis MSX SCC+","Konami Game Collection Vol. 3 (MSX, SCC+)",
           raw,values.tobytes(),rate,values.astype(float)/32768,"Six-lane SCC+ score reconstruction, source SHA256 "+DIGEST)
    n8_rate,values,n8_digest=render_n8()
    if n8_rate!=rate:raise ValueError("Unexpected NES/VRC7 sample rate")
    export("Beginning Of The History - Nemesis Legends NES VRC7","Nemesis Legends (NES APU + VRC7)",
           raw,values.tobytes(),rate,values.astype(float)/32768,
           "Native NTSC arrangement of KGC Vol. 3 SCC+ request $2C. N8 cartridge SHA256 "+n8_digest)


if __name__=="__main__":
    main()
