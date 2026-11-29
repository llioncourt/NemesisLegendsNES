"""Orquestra extração local, retomada e auditoria. O manifesto das entradas é imutável."""
import argparse
import os
import shutil
import sqlite3
import time
from common import *

def spec(jobs):
    J=str(jobs)
    return [
      ("baseline",[],["capture.py","nes_trace.lua","msx_trace.tcl","mesen_isolated.py"],[["capture.py","--frames","3600","--jobs",J]],["Base*/Validation/*/partida/complete.json","Base*/Validation/*/partida/f003600.ram"]),
      ("nes-stages",["baseline"],["capture.py","nes_trace.lua","mesen_isolated.py"],[["capture.py","--stages","--frames","7200","--jobs",J]],["BaseNES/Validation/*/stage-*/complete.json","BaseNES/Validation/*/stage-*/prg.cdl"]),
      ("msx-salamander",[],["salamander_scenarios.py"],[["salamander_scenarios.py"]],["BaseMSX/Validation/*/stage-*/scenario.json"]),
      ("msx-banks-maps",["msx-salamander"],["msx.py"],[["msx.py",name] for name in ("gradius","gradius2","nemesis3","salamander")],["BaseMSX/Validation/*/reassembly.json","BaseMSX/ReverseEngineering/*/*.rebuilt.bin","BaseMSX/Stages/Maps/*/index.json"]),
      ("msx-probes",["msx-banks-maps"],["msx_scenarios.py"],[["msx_scenarios.py"]],["BaseMSX/Validation/*/route-*/result.json","BaseMSX/Validation/*/audio-openmsx/result.json"]),
      ("graphics",["baseline"],["graphics.py"],[["graphics.py"]],["Base*/Graphics/Sprites/*/index.json","Base*/Graphics/Backgrounds/*/index.json"]),
      ("nes-maps",["nes-stages"],["nes_maps.py","msx.py","graphics.py"],[["nes_maps.py"]],["BaseNES/Stages/Maps/nes-gradius-*/index.json","BaseNES/Graphics/Sprites/*/metasprites.json"]),
      ("routes",["nes-maps","graphics"],["routes.py","graphics.py"],[["routes.py","--jobs",J]],["BaseNES/Stages/Events/*/stage-*/route.json"]),
      ("streams",["baseline"],["stream.py","stream.lua","graphics.py"],[["stream.py","--jobs",J]],["BaseNES/Stages/Maps/*/observed-*/index.json","BaseNES/Validation/*/continuous-*/capture.json"]),
      ("terrain-capture",[],["terrain_trace.py","terrain_trace.lua","mesen_isolated.py"],[["terrain_trace.py","--jobs",J]],["BaseNES/Validation/*/terrain-*/trace.json","BaseNES/Validation/*/terrain-*/order.tsv","BaseNES/Validation/*/terrain-*/profiles.tsv","BaseNES/Validation/*/terrain-*/profile-*.bin","BaseNES/Validation/*/terrain-*/scroll.bin"]),
      ("world-raster",[],["world_raster.py","terrain_trace.lua","battle_capture.lua","gauntlet.lua","sound_watch.lua","cartridge_audio_layout.py","mesen_isolated.py"],[["world_raster.py","--jobs",J]],["BaseNES/Validation/*/raster-*/capture.json","BaseNES/Validation/*/raster-*/audio.tsv","BaseNES/Validation/*/raster-*/profiles.tsv","BaseNES/Validation/*/raster-*/order.tsv","BaseNES/Validation/*/raster-*/profile-*.bin"]),
      ("early-raster",["terrain-capture"],["early_raster.py","terrain_trace.lua"],[["early_raster.py","--jobs",J]],["BaseNES/Validation/*/early-*/capture.json"]),
      ("page-witness",["early-raster","world-raster"],["page_witness.py","page_witness.lua","page_proofs.py","cartridge_terrain.py","battle_capture.lua","terrain_trace.py","mesen_isolated.py"],[["page_witness.py","--jobs",J],["page_proofs.py"]],["BaseNES/Validation/*/page-witness-*/capture.json","BaseNES/Validation/*/page-witness-*/proof.json","BaseNES/Validation/*/page-witness-*/*.bin","BaseNES/Validation/*/page-witness-*/*.tsv","Comparacao/paginas-de-borda.json"]),
      ("terrain-cartridges",["early-raster","terrain-capture","world-raster","page-witness"],["cartridge_terrain.py","graphics.py","msx.py"],[["cartridge_terrain.py","--jobs",J]],["BaseNES/Stages/Maps/nes-gradius2-*/index.json","BaseNES/Stages/Maps/nes-salamander-*/index.json","BaseNES/Stages/Maps/nes-salamander-*/stage-*.json.gz","BaseNES/Stages/Maps/nes-gradius2-*/stage-*.json.gz","BaseNES/Stages/Collision/nes-salamander-*/stage-*.json.gz","BaseNES/Stages/Collision/nes-gradius2-*/stage-*.json.gz"]),
      ("terrain-oracle",["terrain-cartridges","streams"],["verify_terrain.py","stream.py"],[["verify_terrain.py","--jobs",J]],["BaseNES/Validation/*/terrain-*/validation.json"]),
      ("world-events",["terrain-cartridges"],["world_events.py","world_events.lua","mesen_isolated.py"],[["world_events.py","--jobs",J]],["BaseNES/Validation/*/world-*/capture.json","BaseNES/Validation/*/world-*/runtime.cdl","BaseNES/Validation/*/world-*/events.tsv","BaseNES/Validation/*/world-*/actors.bin","BaseNES/Stages/Events/*/progression-*.json","BaseNES/Entities/Enemies/*/dispatch-types.json","BaseNES/Entities/Enemies/*/states-*.json.gz"]),
      ("salamander-routes",["msx-banks-maps"],["msx_world.py","msx_collision_watch.tcl"],[["msx_world.py","--jobs",J]],["BaseMSX/Validation/*/world-*/route.json","BaseMSX/Validation/*/world-*/enemigos.bin"]),
      ("salamander-objects",["salamander-routes"],["salamander_objects.py","salamander_type.tcl"],[["salamander_objects.py","--jobs",J]],["BaseMSX/Entities/Enemies/msx-salamander-*/actor-types.json","BaseMSX/Validation/*/salamander-types/type-*.tsv","BaseMSX/Entities/Enemies/msx-salamander-*/poses/*/trajetorias.json.gz"]),
      ("salamander-bosses",["salamander-routes"],["salamander_bosses.py","msx_boss.tcl","msx_collision_watch.tcl"],[["salamander_bosses.py","--jobs",J]],["BaseMSX/Entities/Bosses/msx-salamander-*/bosses.json","BaseMSX/Validation/*/boss-*/boss-frames.bin"]),
      ("battle-capture",["world-events"],["battle_capture.py","battle_capture.lua","gauntlet.lua","mesen_isolated.py"],[["battle_capture.py","--jobs",J],["battle_capture.py","--gauntlet"]],["BaseNES/Validation/*/battle-*/battle.json","BaseNES/Validation/*/battle-*/late.wire","BaseNES/Validation/*/battle-*/progress.tsv","BaseNES/Validation/*/gauntlet-*/battle.json"]),
      ("encounters",["battle-capture","streams"],["encounters.py","late_encounters.py","chr_screen.py","graphics.py"],[["encounters.py"],["late_encounters.py","--jobs",J]],["BaseNES/Entities/Bosses/*/bosses.json","BaseNES/Entities/Bosses/*/arena-*/pixel-proof.json.gz","BaseNES/Entities/Bosses/*/late-encounters.json"]),
      ("gradius2-credits",["battle-capture"],["credit_cards.py","graphics.py","chr_screen.py","encounters.py"],[["credit_cards.py"]],["BaseNES/Text/Original/nes-gradius2-*/creditos/cartoes.json","BaseNES/Text/Original/nes-gradius2-*/creditos/cartao-*.png"]),
      ("terrain-atlas",["terrain-oracle","world-events","battle-capture","encounters"],["terrain_atlas.py","terrain_atlas.html"],[["terrain_atlas.py"]],["Comparacao/atlas-fases.csv","Comparacao/atlas-fases.html","Comparacao/atlas-fases.json","Comparacao/atlas-cobertura.json","Comparacao/terreno-regional.json"]),
      ("chr-registration",["streams"],["chr_screen.py","stream.py"],[["chr_screen.py"]],["BaseNES/Stages/Maps/*/observed-*/chr-proof.json"]),
      ("cutscenes",["msx-banks-maps"],["cutscenes.py"],[["cutscenes.py"]],["BaseMSX/Graphics/Animations/*/*/index.json"]),
      ("controller-codes",["baseline"],["codes.py","codes.lua","mesen_isolated.py"],[["codes.py"]],["BaseNES/HiddenContent/*/controller.json"]),
      ("equipment",["msx-banks-maps","nes-maps"],["mechanics.py"],[["mechanics.py"]],["Base*/Entities/PowerUps/*/upgrades.json"]),
      ("actors",["nes-maps","graphics"],["actors.py"],[["actors.py"]],["BaseNES/Entities/Player/*/player.json","BaseNES/Stages/Spawns/nes-gradius-*/waves.json"]),
      ("msx-content",["graphics","msx-banks-maps","msx-probes"],["msx_content.py"],[["msx_content.py"]],["BaseMSX/Entities/Player/*/ships.json","BaseMSX/HiddenContent/*/verified.json"]),
      ("glyphs",["msx-content","cutscenes"],["japanese.py","font_jp.tcl"],[["japanese.py"]],["BaseMSX/Text/Original/*/japones/mensagens.json","BaseMSX/Text/Original/*/japones/fonte-*.json","BaseMSX/Text/Translations/*/editorial-pt-BR.json"]),
      ("entity-tables",["msx-banks-maps"],["entity_tables.py","msx_entities.tcl","msx_type_probe.tcl"],[["entity_tables.py"]],["BaseMSX/Entities/Enemies/msx-gradius2-*/actor-types.json","BaseMSX/Entities/Enemies/msx-nemesis3-*/actor-types.json","BaseMSX/Validation/*/entity-initialization/initializations.tsv","BaseMSX/Validation/*/entity-initialization/probed/type-*.tsv"]),
      ("music",["msx-banks-maps"],["music.py"],[["music.py","--jobs",J]],["BaseMSX/Audio/Original/*/cmd-*.json","logs/music-errors.json"]),
      ("sweep",["music"],["sweep.py","music.py"],[["sweep.py"]],["BaseMSX/Audio/SFX/*/index.json","BaseMSX/Audio/SFX/*/cmd-*.json"]),
      ("nes-pcm",["baseline"],["nes_pcm.py"],[["nes_pcm.py"]],["BaseNES/Audio/Rendered/*/partida-nestopia.json"]),
      ("msx-pcm",["baseline"],["msx_pcm.py","msx_trace.tcl"],[["msx_pcm.py"]],["BaseMSX/Audio/Rendered/*/partida-openmsx.json"]),
      ("nes-aux",[],["nes_music.py","music.py"],[["nes_music.py","--jobs",J]],["BaseNES/Audio/Original/referencias-nsfe/*/source.json","BaseNES/Audio/Original/referencias-nsfe/*/tracks/*.json","logs/nsfe-errors.json"]),
      ("cartridge-audio",["world-raster","nes-aux"],["cartridge_sound.py","cartridge_audio_layout.py","nes_music.py","music.py"],[["cartridge_sound.py","--jobs",J]],["BaseNES/Audio/Original/nes-*/comandos/index.json","BaseNES/Audio/Original/nes-*/comandos/cmd-*.json","BaseNES/Audio/Original/nes-*/comandos/cmd-*.apu.gz","BaseNES/Audio/Rendered/nes-*/comandos/*.flac"]),
      ("cartridge-PCM",["cartridge-audio"],["pcm_catalog.py"],[["pcm_catalog.py","--jobs",J]],["BaseNES/Audio/Rendered/nes-*/PCM.json"]),
      ("sound-oracle",["cartridge-audio"],["sound_oracle.py","driver_oracle.lua","mesen_isolated.py"],[["sound_oracle.py","--jobs",J]],["BaseNES/Validation/*/sound-driver/index.json","BaseNES/Validation/*/sound-driver/cmd-*.apu.gz","BaseNES/Validation/*/sound-driver/cmd-*.json"]),
      ("sound-board",["sound-oracle"],["sound_board.py","sound_board.lua","mesen_isolated.py"],[["sound_board.py","--jobs",J]],["Comparacao/placa-de-audio-nes.json","BaseNES/Validation/*/sound-board-*/sonda.nes","BaseNES/Validation/*/sound-board-*/ensaio.json","BaseNES/Validation/*/sound-board-*/controle.apu.gz"]),
      ("sound-hardware",["sound-board"],["sound_hardware.py","music.py"],[["sound_hardware.py","--jobs",J]],["BaseNES/Audio/Instruments/nes-*/indice-APU.json","BaseNES/Audio/Instruments/nes-*/cmd-*.json","BaseNES/Audio/MIDI/nes-*/APU/*.mid"]),
      ("native-music-matching",["sound-hardware","music","sweep","streams"],["native_music_match.py","motifs.py","music.py"],[["native_music_match.py"]],["Comparacao/musica-dos-cartuchos.json","BaseNES/Validation/*/native-music-gameplay.json"]),
      ("cartridge-slot",["salamander-routes"],["cross_slot.py"],[["cross_slot.py"]],["BaseMSX/Mechanics/msx-salamander-*/segundo-cartucho.json","BaseMSX/Mechanics/msx-salamander-*/dados-do-segundo-cartucho.bin"]),
      ("repeat",["baseline"],["repeat.py"],[["repeat.py"]],["checkpoints/reproducibilidade.json"]),
      ("static",["nes-stages","repeat","world-events"],["static.py","music.py"],[["static.py"]],["BaseNES/Validation/*/code-coverage.json","Base*/Metadata/revision-differences.json"]),
      ("screen-words",["baseline","nes-stages","graphics"],["screen_text.py"],[["screen_text.py"]],["Base*/Text/Original/*/screen-words.json","Base*/Graphics/UI/*/observed-scenes.json"]),
      ("classic-world",["msx-banks-maps"],["classic_world.py","gradius_classic_world.tcl","gradius_classic_guard.tcl"],[["classic_world.py","--jobs",J]],["BaseMSX/Stages/Maps/msx-gradius-*/route-index.json","BaseMSX/Stages/Events/msx-gradius-*/stage-*.json","BaseMSX/Stages/Events/msx-gradius-*/bonus.json","BaseMSX/Validation/msx-gradius-*/classic-*/capture.json"]),
      ("classic-actors",["classic-world"],["classic_actors.py"],[["classic_actors.py"]],["BaseMSX/Entities/Enemies/msx-gradius-*/actor-types.json"]),
      ("visual-matching",["classic-world","classic-actors","graphics","nes-maps","msx-banks-maps","streams","terrain-oracle","salamander-bosses","salamander-objects","encounters","entity-tables","actors","msx-content"],["visual_compare.py","gpu_terrain.py","terrain.cu","../config/gpu.lock.json"],[["visual_compare.py"]],["Comparacao/silhuetas.json","Comparacao/silhuetas-de-entidades.json","Comparacao/estrutura-das-fases.json"]),
      ("event-text-matching",["actors","world-events","msx-content","glyphs","screen-words"],["semantic_candidates.py"],[["semantic_candidates.py"]],["Comparacao/ondas-candidatas.json","Comparacao/textos-candidatos.json"]),
      ("music-matching",["nes-stages","streams","nes-aux","sweep"],["motifs.py"],[["motifs.py"]],["Comparacao/motivos-musicais.json","BaseNES/Validation/*/audio-motifs.json"]),
      ("nemesis3-character-scenes",["msx-banks-maps","msx-probes"],["nemesis3_scene.py","nemesis3_scene.tcl","nemesis3_condition.tcl","nemesis3_defeat.tcl","character_scenes.py"],[["nemesis3_scene.py","--jobs",J],["character_scenes.py"]],["BaseMSX/Stages/Maps/msx-nemesis3*/cena-*/cena.json","BaseMSX/Entities/Bosses/msx-nemesis3*/cenas.json"]),
      ("classic-camera",["nes-maps","sweep"],["cnrom_route.py","cnrom_route.lua","cnrom_screen.lua","cnrom_raster.py","cnrom_index.py"],[["cnrom_route.py","--video","--jobs",J],["cnrom_raster.py"],["cnrom_index.py"]],["BaseNES/Stages/Maps/nes-gradius-*/camera/index.json","Comparacao/gradius-nes.html"]),
      ("classic-articulated",["classic-actors","nes-maps","sweep"],["cnrom_route.py","cnrom_route.lua","cnrom_arm_video.lua","cnrom_motion.py","msx_classic_arms.py"],[["cnrom_route.py","--jobs",J],["cnrom_motion.py"],["msx_classic_arms.py"]],["Base*/Entities/Enemies/*/tentaculos/entidade.json","BaseNES/Stages/Events/*/percursos.json","BaseNES/Stages/Collision/nes-gradius-*/stage-05.json.gz"]),
      ("nemesis2-progression",["msx-banks-maps"],["nemesis2_paths.py","nemesis2_route.tcl","nemesis2_oracle.py","nemesis2_oracle.tcl"],[["nemesis2_paths.py","--jobs",J]],["BaseMSX/Stages/Events/msx-gradius2*/viagem.json","BaseMSX/Mechanics/msx-gradius2*/viagem.json","BaseMSX/Validation/msx-gradius2*/limites/oraculo.json"]),
      ("classic-nes-screens",["sweep"],["classic_selftest.py","classic_selftest.lua","classic_screens.py"],[["classic_selftest.py","--jobs",J],["classic_screens.py"]],["BaseNES/Text/Original/*/gradius/pacotes.json","BaseNES/Text/Original/*/gradius/letreiros.json","BaseNES/HiddenContent/*/autoteste.json"]),
      ("stage-identities",["classic-camera","classic-articulated","nemesis3-character-scenes","visual-matching","salamander-routes","world-raster","encounters"],["stage_links.py","classic_landmarks.py"],[["stage_links.py"]],["Comparacao/fases-identificadas.json","Comparacao/fases-identificadas.html","Comparacao/recortes-de-fases/*.png"]),
      ("wave-witness",["world-events","actors","classic-nes-screens"],["wave_witness.py","wave_witness.lua","world_raster.py","battle_capture.lua","gauntlet.lua","cnrom_route.lua","mesen_isolated.py"],[["wave_witness.py","--jobs",J]],["BaseNES/Validation/*/wave-witness-*/capture.json","BaseNES/Validation/*/wave-witness-*/*.tsv"]),
      ("msx-wave-witness",["classic-actors","nemesis2-progression","msx-content"],["msx_wave_runs.py","msx_wave_slots.tcl","msx_wave_classic.tcl","nemesis2_route.tcl","msx_collision_watch.tcl","msx_wave_tables.py","msx_wave_generators.py"],[["msx_wave_runs.py","--jobs",J],["msx_wave_tables.py"],["msx_wave_generators.py"]],["BaseMSX/Validation/*/wave-witness-*/capture.json","BaseMSX/Validation/*/wave-witness-*/trace.tsv","BaseMSX/Stages/Spawns/*/wave-index.json","BaseMSX/Stages/Spawns/*/generator-windows.json"]),
      ("native-wave-check",["actors","world-events"],["native_waves.py","wave_oracle.py","wave_oracle.lua","mesen_isolated.py"],[["native_waves.py"],["wave_oracle.py","--jobs",J]],["BaseNES/Stages/Spawns/*/native-dispatch.json","BaseNES/Validation/*/wave-oracle-*/validation.json","BaseNES/Validation/*/wave-oracle-*/results.bin","BaseNES/Validation/*/wave-oracle-*/reader.nsfe"]),
      ("wave-arenas",["nemesis3-character-scenes","wave-witness","salamander-bosses","encounters"],["arena_wave.lua","arena_wave.py","arena_roles.py","solar_wave.py","fortress_wave.py","msx_arena_trigger.py","msx_collision_watch.tcl","battle_capture.lua"],[["arena_wave.py","--jobs",J],["arena_wave.py","--effects"],["msx_arena_trigger.py"],["arena_roles.py"],["solar_wave.py"],["fortress_wave.py","--jobs",J]],["Comparacao/guarda-da-fortaleza.json","BaseNES/Validation/*/solar-wave/*/arena.wire","BaseNES/Validation/*/solar-wave/effect.json","BaseMSX/Validation/*/solar-wave-entry.json","BaseNES/Validation/*/arena-wave-*/*/arena.wire","BaseNES/Validation/*/arena-wave-*/*/capture.json","BaseNES/Validation/*/arena-wave-*/role.json","BaseNES/Validation/*/arena-wave-*/effect.json","BaseNES/Validation/*/arena-wave-*/comparacao.png","BaseMSX/Validation/*/arena-entry-*/proof.json","Comparacao/ondas-das-arenas.json"]),
      ("msx-audio-requests",["msx-probes"],["msx_audio_replay.py","audit_audio_requests.py"],[["msx_audio_replay.py"],["audit_audio_requests.py"]],["BaseMSX/Validation/*/audio-openmsx/replay-pedidos.json","BaseMSX/Validation/*/audio-openmsx/replay-driver.bin.gz","Comparacao/replay-musical-msx.json"]),
      ("wave-comparison",["wave-arenas","native-wave-check","wave-witness","msx-wave-witness","stage-identities","page-witness"],["wave_ledger.py","wave_review.html","opening_formations.py","wave_regional.py"],[["wave_ledger.py"],["wave_regional.py"]],["Comparacao/ondas-regionais.csv","Comparacao/ondas-regionais.json","Comparacao/ondas-por-registro.*","Comparacao/ondas-msx-para-nes.*","Comparacao/ondas-relacoes.json","Comparacao/ondas-cobertura.json","Comparacao/curvas-de-entrada.json","Comparacao/ondas-e-paginas.html"]),
      ("catalog",["wave-comparison","nemesis2-progression","classic-nes-screens","cartridge-PCM","stage-identities","classic-actors","static","gradius2-credits","native-music-matching","cartridge-slot","actors","msx-content","visual-matching","music-matching","screen-words","routes","nes-pcm","msx-pcm","cutscenes","chr-registration","controller-codes","equipment","event-text-matching","entity-tables","encounters","terrain-atlas"],["catalog.py"],[["catalog.py"]],["Comparacao/correspondencias.sqlite","Comparacao/matriz.csv","Comparacao/relacoes.json"]),
      ("audit",["msx-audio-requests","catalog"],["audit.py","audit_wave_evidence.py","audit_wave_regional.py","audit_classic.py","audit_character_scenes.py","audit_classic_nes.py","audit_tentacles.py","audit_nemesis2.py"],[["audit.py"]],["Comparacao/auditoria.json","Base*/Manifest/arquivos.json"]),
      ("report",["audit"],["report.py","relatorio.template.html"],[["report.py"]],["Comparacao/relatorio.md","Comparacao/relatorio.html","Comparacao/catalogo.js","Comparacao/cobertura.json","Comparacao/auditoria.md"])
    ]

def output_hash(patterns):
    files=set()
    for pat in patterns:
        batch=list(ROOT.glob(pat))
        if not batch:return None
        files.update(f for f in batch if f.is_file())
    return sha(json.dumps([(rel(f),file_sha(f)) for f in sorted(files)],separators=(",",":")).encode())

def fresh(dest):
    target=Path(dest).resolve()
    if target.exists() and any(target.iterdir()):raise ValueError("O destino de reprodução deve estar vazio")
    if ROOT.is_relative_to(target) or (target.is_relative_to(ROOT) and not target.is_relative_to(ROOT/"cache")):raise ValueError("Use uma pasta independente ou uma subpasta de cache para a segunda execução")
    target.mkdir(parents=True,exist_ok=True)
    for name in ("tools","config","vendor"):
        shutil.copytree(ROOT/name,target/name,dirs_exist_ok=True,ignore=shutil.ignore_patterns("__pycache__","work","Debugger","SaveStates","Saves",".git"))
    for name in ("README.md","Reproduzir.cmd"):
        shutil.copyfile(ROOT/name,target/name)
    for name in ("BaseMSX","BaseNES"):
        for directory in FOLDERS:(target/name/directory).mkdir(parents=True,exist_ok=True)
        shutil.copytree(ROOT/name/"ROMs",target/name/"ROMs",dirs_exist_ok=True)
        shutil.copyfile(ROOT/name/"Manifest/roms.json",target/name/"Manifest/roms.json")
    shutil.copyfile(ROOT/"BaseMSX/Metadata/candidatos-do-acervo.json",target/"BaseMSX/Metadata/candidatos-do-acervo.json")
    for p in (ROOT/"BaseNES/Audio/Original/referencias-nsfe").glob("*/input.nsfe"):
        q=target/rel(p);q.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,q)
    for directory in ("Comparacao","checkpoints","logs","cache"):(target/directory).mkdir(exist_ok=True)
    print(target/"Reproduzir.cmd")
def main():
    p=argparse.ArgumentParser();p.add_argument("--jobs",type=int,default=max(1,min(4,os.cpu_count() or 1)));p.add_argument("--verify",action="store_true");p.add_argument("--seal",action="store_true",help="Registra etapas já executadas após auditoria independente");p.add_argument("--fresh");args=p.parse_args()
    if args.fresh:return fresh(args.fresh)
    for folder in ("logs","checkpoints","Comparacao","cache"):(ROOT/folder).mkdir(parents=True,exist_ok=True)
    for row in corpus():
        if file_sha(ROOT/row["rom"])!=row["sha256"]:raise ValueError("Falha na origem "+row["id"])
    for row in read(ROOT/"config/native.lock.json"):
        assert file_sha(ROOT/"vendor"/row["file"])==row["sha256"]
    if args.verify:
        total=0
        for platform in ("MSX","NES"):
            for f in read(ROOT/("Base"+platform)/"Manifest/arquivos.json"):
                if file_sha(ROOT/f["path"])!=f["sha256"]:raise ValueError(f["path"])
                total+=1
        print("Integridade confirmada em",total,"arquivos das bases.",flush=True)
        launch([PY,"-X","utf8",ROOT/"tools/audit.py"],timeout=3000,log=ROOT/"logs/verify.log")
        return
    if args.seal:assert read(ROOT/"Comparacao/auditoria.json")["technical_checks_passed"]
    stages=spec(args.jobs);sigs={};cp=ROOT/"checkpoints/etapas.json"
    entries=read(cp) if cp.exists() else {}
    shared=[file_sha(ROOT/"config"/name) for name in ("corpus.json","native.lock.json","dependencies.lock.json")]+[file_sha(ROOT/"tools/common.py")]
    for name,deps,scripts,commands,outputs in stages:
        signature=sha(json.dumps([shared,[sigs[q] for q in deps],[(s,file_sha(ROOT/"tools"/s)) for s in scripts]],sort_keys=True).encode())
        observed=output_hash(outputs);prev=entries.get(name,{})
        if not args.seal and (not observed or prev.get("signature")!=signature or prev.get("output_hash")!=observed):
            for i,(script,*params) in enumerate(commands):
                launch([PY,"-X","utf8",ROOT/"tools"/script,*params],timeout=10800,log=ROOT/"logs"/f"pipeline-{name}-{i}.log")
            observed=output_hash(outputs)
        if not observed:raise ValueError("Etapa incompleta "+name)
        sigs[name]=sha((signature+observed).encode());entries[name]={"signature":signature,"output_hash":observed,"inputs":deps,"outputs":outputs}
        dump(cp,entries);print(name,"verificada",flush=True)
if __name__=="__main__":main()
