r"""Refaz o catálogo de assets a partir das ROMs locais com o Python contido no projeto.
Uso: .\vendor\python\python.exe tools/extrair_assets_rom.py [--rom ID] [--refazer]
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from common import ROOT,base,corpus_ativo,dump,read

def main():
    options=argparse.ArgumentParser(description="Extração estática dos cartuchos de MSX e NES")
    options.add_argument("--rom",help="ID completo ou trecho exclusivo do ID de uma ROM")
    options.add_argument("--refazer",action="store_true",help="Repete inclusive as etapas com checkpoint válido")
    options.add_argument("--galerias-regionais", action="store_true", help="Republica também as galerias das revisões arquivadas")
    args=options.parse_args()
    allrows=corpus_ativo();rows=[r for r in allrows if not args.rom or args.rom in r["id"]]
    if not rows:options.error("ROM fora do inventário")
    engines=ROOT/"tools"
    def script(name):return engines/(name+".py")
    from datetime import datetime, timezone
    log_dir=ROOT/"logs"
    log_dir.mkdir(exist_ok=True)
    log=log_dir/("assets-rom-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")+".log")
    def log_line(line):
        with log.open("a",encoding="utf8") as stream:stream.write(line+"\n")
    log_line("Extração direta de "+str(len(rows))+" ROMs")
    for row in rows:log_line(row["id"]+" "+row["sha256"])
    def call(name,*arguments):
        command=[sys.executable,"-X","utf8",str(script(name)),*arguments]
        log_line(name+" "+" ".join(arguments))
        with subprocess.Popen(command,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding="utf8",errors="replace") as child:
            for line in child.stdout:
                print(line,end="",flush=True)
                log_line(line.rstrip("\r\n"))
            status=child.wait()
        if status:raise subprocess.CalledProcessError(status,command)
    check=ROOT/"Comparacao/checkpoints-extracao"
    def step(name,section,targets,params):
        live=[(r,base(r)/"AssetsROM"/r["id"]/("index-"+section+".json")) for r in targets]
        if not live:return
        # O resumo incorpora o Python dos extratores e dos decodificadores nativos utilizados.
        fingerprints=hashlib.sha256()
        shared=sorted(engines.glob("asset_*.py"))+[engines/"asset_gallery.html",engines/"common.py",engines/"graphics.py",engines/"cartridge_terrain.py",engines/"credit_cards.py",engines/"classic_screens.py",engines/"nes_maps.py",engines/"music.py",engines/"japanese.py",engines/"cartridge_audio_layout.py"]
        for fn in shared:fingerprints.update(fn.read_bytes())
        for r,out in live:
            fingerprints.update(r["sha256"].encode())
            if r["platform"]=="MSX":
                for fn in sorted((ROOT/"vendor"/("msx-"+r["game"])/"tools").glob("*.py")):fingerprints.update(fn.read_bytes())
        signature=fingerprints.hexdigest()
        stamp=check/(name+"-"+("-".join(r["id"] for r,_ in live) if len(live)<3 else "grupo")+".json")
        if not args.refazer and stamp.is_file() and read(stamp).get("signature")==signature and all(out.exists() and
                   all((ROOT/x["file"]).is_file() for x in read(out)["assets"]) for _,out in live):
            log_line(name+" · checkpoint "+", ".join(r["id"] for r,_ in live))
            return
        call(name,*params)
        for r,out in live:
            if not out.is_file():raise RuntimeError(str(out))
        dump(stamp,{"signature":signature,"indexes":[str(out.relative_to(ROOT)) for r,out in live]})
    for r in rows:
        game,id=r["game"],r["id"]
        if r["platform"]=="MSX":
            for name,section in (("asset_msx_ships","naves"),("asset_msx_scenes","cenas"),("asset_msx_objects","objetos")):step(name,section,[r],[game])
            if game!="gradius":step("asset_msx_projectiles","disparos",[r],[game])
            if game!="salamander":step("asset_equipment","equipamento",[r],[game])
            if game=="gradius":
                step("asset_big_core","big-core",[r],[id])
                step("asset_gradius_msx_moai","moais",[r],[])
                step("asset_gradius_msx_arms","bracos-fase-6",[r],[])
                step("asset_gradius_msx_text","mensagens",[r],[])
                step("asset_gradius_squadrons","esquadroes",[r],[])
                step("asset_moai_shots","tiros-moais",[r],[id])
            if game=="salamander":
                step("asset_dialogue","dialogos",[r],[])
                step("asset_salamander_msx_title","titulo",[r],[])
                step("asset_salamander_msx_endings","finais-narrativos",[r],[])
                step("asset_salamander_bosses","camadas-chefes",[r],[])
                step("asset_salamander_brain","cerebro",[r],[])
                step("asset_salamander_msx_encontros","encontros",[r],[])
                step("asset_salamander_ships","naves-duplas",[r],[])
            if game=="nemesis3":
                step("asset_nemesis3_bosses","chefes-do-cartucho",[r],[])
                step("asset_nemesis3_terrain_motion","cenario-animado",[r],[])
                step("asset_nemesis3_turrets","torretas",[r],[])
                step("asset_nemesis3_title","titulo",[r],[])
                step("asset_nemesis3_story","historia",[r],[])
                step("asset_nemesis3_captions","mensagens",[r],[])
            if game=="gradius2":
                step("asset_gradius2_enemies","inimigos-de-cenario",[r],[])
                step("asset_msx_gradius2_turrets","torretas-e-disparos",[r],[])
                step("asset_story","historia",[r],[])
                step("asset_gradius2_burst","impacto",[r],[])
            step("asset_score","audio",[r],[id])
            if game!="gradius":step("asset_percussion","percussao",[r],[id])
        else:
            if game=="gradius":
                step("asset_nes_classic","cnrom",[r],[id])
                step("asset_big_core","big-core",[r],[id])
                step("asset_gradius_moai","moais",[r],[id])
                step("asset_gradius_nes_squadrons","esquadroes",[r],[id])
                step("asset_gradius_arms","bracos-fase-5",[r],[id])
                step("asset_moai_shots","tiros-moais",[r],[id])
                for name,section in (("asset_animations","animacoes"),("asset_gradius_ending","final")):step(name,section,[r],[id])
            else:
                step("asset_nes_banked","bancos",[r],[id])
                step("asset_nes_ships","naves-jogaveis",[r],[id])
                if game=="gradius2":
                    step("asset_gradius2_maps","mudancas",[r],[])
                    step("asset_gradius2_bird","ave-de-fogo",[r],[])
                    step("asset_credits","creditos",[r],[])
                    step("asset_gradius2_title","titulo",[r],[])
                    step("asset_gradius2_samples","amostras-dmc",[r],[])
                else:
                    step("asset_lifeforce_title","titulo",[r],[id])
                    step("asset_lifeforce_arm","tentaculo",[r],[id])
                    step("asset_lifeforce_moais","moais-fase-final",[r],[id])
                    step("asset_lifeforce_asteroids","asteroides",[r],[id])
                    step("asset_lifeforce_eruptions","erupcoes",[r],[id])
                    step("asset_lifeforce_fire_waves","ondas-de-fogo",[r],[id])
                    step("asset_lifeforce_final","chefe-final",[r],[id])
                    step("asset_lifeforce_final_waves","ondas-finais",[r],[id])
                    step("asset_lifeforce_ending","encerramento",[r],[id])
                    if r["region"]=="Japan":step("asset_salamander_credits","retratos",[r],[])
                step("asset_nes_boss_layers","chefes-de-fundo",[r],[id])
                if game=="gradius2":
                    step("asset_gradius2_formations","formacoes",[r],[])
                    step("asset_gradius2_turret_shot","bala-da-torreta",[r],[])
                step("asset_nes_spawn_poses","inimigos-por-onda",[r],[id])
            step("asset_nes_scores","audio",[r],[id])
            step("asset_nes_percussion","percussao",[r],[id])
        step("asset_audio","audicoes",[r],[id])
        step("asset_fonts","fontes",[r],[id])
        if r["platform"]=="NES" and game=="gradius2":step("asset_gradius2_sound_mode","modo-de-som",[r],[])
    if args.rom and not all((base(r)/"AssetsROM"/r["id"]/"index-fontes.json").exists() for r in allrows):
        print("Os arquivos e os índices desta ROM estão prontos. A comparação global exige a extração dos outros cartuchos.")
        return
    call("asset_catalog")
    if args.galerias_regionais:
        call("asset_audio","par")
        for name in ("asset_showcase", "asset_enemy_gallery", "asset_squad_gallery", "asset_gradius2_formation_gallery",
                     "asset_encounters_gallery", "asset_encounters_audit", "asset_eruption_gallery", "asset_ending_gallery",
                     "asset_fire_wave_gallery", "asset_sound_mode_gallery", "asset_arm_audit", "asset_msx_gradius2_mount_audit",
                     "asset_lifeforce_final_gallery", "asset_lifeforce_final_audit", "asset_nemesis3_motion_gallery",
                     "asset_nemesis3_motion_audit", "asset_gradius2_formation_audit", "asset_title_gallery",
                     "asset_enemy_audit", "asset_squad_audit", "asset_percussion_gallery", "asset_percussion_audit"):
            call(name)
    call("verificar_assets_rom")

if __name__=="__main__":main()
