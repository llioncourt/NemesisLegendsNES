"""Confronta todos os pares do corpus calculados pela CPU e pela GPU local."""
import os
from common import ROOT, PY, dump, launch, read, file_sha

def main():
    outcomes={}
    for mode in ("cpu","cuda"):
        launch([PY,"-X","utf8",ROOT/"tools/visual_compare.py"],env=dict(os.environ,NEMESIS_COMPUTE=mode),timeout=900,log=ROOT/"logs"/f"pares-{mode}.log")
        outputs=ROOT/"Comparacao/estrutura-das-fases.json"
        outcomes[mode]={"sha256":file_sha(outputs),"pairs":len(read(outputs)),"device":read(ROOT/"logs/comparacao-gpu.json")}
    identical=outcomes["cpu"]["sha256"]==outcomes["cuda"]["sha256"]
    dump(ROOT/"checkpoints/aceleracao.json",{"identical":identical,"runs":outcomes})
    if not identical:raise ValueError("As matrizes completas diferem.")
    print(outcomes["cuda"]["pairs"],"alinhamentos idênticos em CPU e CUDA.")
if __name__=="__main__":main()
