"""Melhorias do primeiro Gradius. Liga ativação, função e efeito a bytes de cada cartucho."""
from common import *
from nes_maps import once
ROLES=[
 ("speed","SPEED UP","Aumenta a velocidade da nave.","O MSX usa a tabela de direções e escalões. O NES atualiza o valor em 0040.",[(2,0x9af6),(2,0x9b4d)],["e640a9008542","a540186902c9109002"]),
 ("missile","MISSILE","Acrescenta um projétil que cai até o terreno e o acompanha.","Cada plataforma consulta suas próprias células de terreno e atualiza a posição com rotinas distintas.",[(2,0x9ee0),(2,0x9f49)],["a541d0d0e641","a20886a8a000a6a8bd"]),
 ("double","DOUBLE","Ativa a arma com disparo duplo e componente ascendente.","Tabelas de tiro, dinâmica e componentes gráficos são específicos do cartucho.",[(2,0x9d05),(2,0x9d6f)],["a9028598a544c598","a544c902f00aa5359d"]),
 ("laser","LASER","Seleciona o disparo laser da nave.","O MSX tem uma rotina própria para recortar o laser ao mapa. O NES escolhe parâmetros dos slots de tiro pelo modo de arma.",[(2,0x9ebb),(2,0x9fe6)],["a901d0eaa545c902","a2008698bd2301f040"]),
 ("option","OPTION","Adiciona acompanhantes que seguem a nave e disparam.","O rastro da nave e a composição dos acompanhantes usam tabelas e periodicidades específicas.",[(2,0x9c41),(2,0x9ce5)],["a545c902b0aae645","a645ca301cfe4101bd"]),
 ("shield","SHIELD","Absorve impactos e perde unidades de proteção.","O contador fica em E201 no MSX e em 0046 no NES. As rotinas de contato consomem o respectivo contador.",[(1,0x73f4),(1,0x740c)],["a546d0e8a9058546","a546f015c646b90c01"])]
def main():
    for r in corpus():
        if r["game"]!="gradius":continue
        raw=(ROOT/r["rom"]).read_bytes();rid=r["id"];b=base(r);items=[]
        if r["platform"]=="MSX":banks=read(b/"Validation"/rid/"reassembly.json")
        for key,name,effect,change,z80,nes in ROLES:
            refs=[]
            if r["platform"]=="MSX":
                for bank,cpu in z80:
                    offset=8192*bank+cpu-banks[bank]["origin"];refs.append({"bank":bank,"cpu":cpu,"file_offset":offset,"bytes_hex":raw[offset:offset+20].hex(),"listing":banks[bank]["listing"]})
            else:
                p=raw[r["prg_start"]:r["prg_start"]+r["prg_size"]]
                for sig in nes:
                    cpu=once(p,bytes.fromhex(sig));off=r["prg_start"]+cpu-32768;refs.append({"cpu":cpu,"file_offset":off,"bytes_hex":raw[off:off+20].hex(),"listing":rel(b/"ReverseEngineering"/rid/f"prg-{(cpu-32768)//8192:02d}.asm")})
            items.append({"id":rid+":upgrade:"+key,"rom_id":rid,"name":name,"function":effect,"adaptation":change,"code_references":refs,"evidence":"dois locais do código da revisão e papel no controle, disparo ou colisão"})
        dump(b/"Entities/PowerUps"/rid/"upgrades.json",items)
if __name__=="__main__":main()
