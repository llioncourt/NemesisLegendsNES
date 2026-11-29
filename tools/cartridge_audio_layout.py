"""Endereços e bancos das entradas originais de áudio de cada revisão, por assinatura de instruções."""
from common import ROOT

def layout(r):
    raw=(ROOT/r["rom"]).read_bytes()
    banks=list(range(4)) if r["game"]=="gradius" else [12,13,14,15] if r["game"]=="gradius2" else [6,7,14,15]
    starts=[r["prg_start"]+8192*k for k in banks]
    image=b"".join(raw[o:o+8192] for o in starts)
    first=r["game"]=="gradius";g2=r["game"]=="gradius2"
    initpat="85df8a489848a5df" if first else "8d9401c98890034c" if g2 else "8de006f004c947d0"
    tickpat="a2b0a00086f884f9" if first else "20888120be81ad1540" if g2 else "adec06d005aded06f016a524"
    a=image.index(bytes.fromhex(initpat));t=image.index(bytes.fromhex(tickpat))
    return image,{"init_cpu":0x8000+a,"tick_cpu":0x8000+t,"init_PRG":starts[a//8192]+a%8192-r["prg_start"],
                  "tick_PRG":starts[t//8192]+t%8192-r["prg_start"],"bank_numbers":banks,"source_offsets":starts,
                  "init_signature":initpat,"tick_signature":tickpat}
