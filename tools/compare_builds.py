"""Confronta duas construções concluídas pelos manifestos e pelo conteúdo das tabelas."""
from collections import Counter
import argparse
from pathlib import Path
import sqlite3
from PIL import Image, ImageChops
from common import ROOT, dump, file_sha, read, write


def manifest_by_path(root):
    items = {}
    for system in ("MSX", "NES"):
        for item in read(root / ("Base" + system) / "Manifest/arquivos.json"):
            if item["path"] in items:
                raise ValueError(item["path"])
            items[item["path"]] = item["sha256"]
    return items


def compare_tables(left, right):
    tables = ("rom", "element", "relation", "member", "evidence", "assessment", "candidate")
    rows = {}
    for table in tables:
        # A ordenação independe do rowid e da ordem física de inserção.
        def records(connection):
            fields = connection.execute(f'PRAGMA table_info("{table}")').fetchall()
            key = [f[0] for f in sorted((f for f in fields if f[5]), key=lambda f: f[5])]
            return {tuple(row[i] for i in key): row for row in connection.execute(f'SELECT * FROM "{table}"')}
        a = records(left)
        b = records(right)
        difer = [list(i) for i in sorted(a.keys() & b.keys()) if a[i] != b[i]]
        rows[table] = {
            "primary_rows": len(a), "clean_rows": len(b), "common_keys": len(a.keys() & b.keys()),
            "equal_rows": len(a.keys() & b.keys()) - len(difer),
            "different_keys": difer, "only_primary": sorted(a.keys()-b.keys()),
            "only_clean": sorted(b.keys()-a.keys())
        }
    return rows


def group(name):
    parts = name.split("/")
    return "/".join(parts[:3] if parts[1] in ("Stages", "Audio", "Text", "Entities", "Graphics") else parts[:2])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("reproduction", type=Path)
    reproduction = parser.parse_args().reproduction.resolve()
    if reproduction == ROOT:
        raise ValueError("Indique a segunda construção.")
    for root in (ROOT, reproduction):
        assert read(root/"Comparacao/auditoria.json")["technical_checks_passed"]
    first, second = manifest_by_path(ROOT), manifest_by_path(reproduction)
    common = first.keys() & second.keys()
    differences = []; png_pixels=Counter(); physical=Counter()
    counters = {}; wave_proofs=Counter();wave_mismatch=[]
    def new_capture(name):
        probes=("/page-witness-","/wave-witness-","/wave-oracle-","/arena-wave-","/arena-entry-","/solar-wave","/replay-driver.bin.gz","/replay-pedidos.json","/wave-index.json","/generator-windows.json","/native-dispatch.json","/sound-board-","/cnrom-video-07/pagina-12-")
        return any(k in name for k in probes) and name.endswith((".bin",".tsv",".wire",".nsfe",".gz",".json",".png",".ppu",".oam",".ram",".nes")) and "/userdata/" not in name
    unmatched=sorted(k for k in first.keys()^second.keys() if new_capture(k))
    assert not unmatched,unmatched[:12]
    for name in sorted(common):
        evidence = counters.setdefault(group(name), Counter())
        match = first[name] == second[name]
        observed=new_capture(name)
        if observed:
            wave_proofs["common"]+=1;wave_proofs["identical"]+=int(match)
            if not match:wave_mismatch.append(name)
        if observed or name.endswith((".ram",".vram",".vdp",".ppu",".oam",".cdl","/apu.bin","/psg.bin",".wire",".apu.gz","/scroll.bin","/actors.bin","/camera.bin","/cuadros.bin","/enemigos.bin","/frames.bin","/windows.bin","/bracos.bin","/bracos-video.bin",".nam",".regs.gz",".mid",".wav",".flac",".rebuilt.bin")) or ("/Validation/" in name and ("/ram-" in name or "/vram-" in name)):
            physical["common"]+=1;physical["identical"]+=int(match)
        evidence["common"] += 1
        evidence["identical" if match else "different"] += 1
        if not match:
            item={"path": name, "primary_sha256": first[name], "clean_sha256": second[name]}
            if name.lower().endswith(".png"):
                with Image.open(ROOT/name) as one, Image.open(reproduction/name) as two:
                    a,b=one.convert("RGB"),two.convert("RGB")
                    same=a.size==b.size and ImageChops.difference(a,b).getbbox() is None
                item["decoded_RGB_identical"]=same
                png_pixels["RGB_identical" if same else "RGB_different"]+=1
                if not same and name.startswith("BaseMSX/Validation/"):
                    p=Path(name)
                    if p.name.startswith("ver-"):
                        tag=p.stem[4:];hardware=(p.with_name("vram-"+tag+".bin"),p.with_name("vdp-"+tag+".txt"))
                    else:hardware=(p.with_suffix(".vram"),p.with_suffix(".vdp"))
                    twin=all(f.as_posix() in common and first[f.as_posix()]==second[f.as_posix()] for f in hardware)
                    item["same_time_VRAM_and_VDP_identical"]=twin
                    if twin:
                        item["same_time_hardware_files"]=[f.as_posix() for f in hardware]
                        png_pixels["RGB_different_with_same_video_hardware"]+=1
            differences.append(item)
    assert not wave_mismatch,wave_mismatch[:10]
    exports = {}
    for source in sorted((ROOT/"Comparacao").iterdir()):
        if source.suffix not in (".csv", ".json", ".js", ".html", ".md") or not (reproduction/"Comparacao"/source.name).is_file():
            continue
        a, b = file_sha(source), file_sha(reproduction/"Comparacao"/source.name)
        exports[source.name] = {"identical": a == b, "primary_sha256": a, "clean_sha256": b}
    with sqlite3.connect(ROOT/"Comparacao/correspondencias.sqlite") as left, sqlite3.connect(reproduction/"Comparacao/correspondencias.sqlite") as right:
        tables = compare_tables(left, right)
    required_exports=("atlas-fases.json","atlas-fases.html","atlas-cobertura.json","gradius-nes.html","paginas-de-borda.json","ondas-e-paginas.html",
                      "ondas-por-registro.json","ondas-por-registro.csv","ondas-msx-para-nes.json","ondas-msx-para-nes.csv","ondas-regionais.json","ondas-regionais.csv",
                      "ondas-cobertura.json","ondas-relacoes.json","curvas-de-entrada.json","ondas-das-arenas.json","guarda-da-fortaleza.json","auditoria-ondas-e-paginas.json",
                      "placa-de-audio-nes.json","replay-musical-msx.json","matriz.csv","relatorio.md","relatorio.html")
    assert all(exports.get(k,{}).get("identical") for k in required_exports),[k for k in required_exports if not exports.get(k,{}).get("identical")]
    assert all(t["equal_rows"]==t["primary_rows"]==t["clean_rows"] for t in tables.values())
    first_only = sorted(first.keys()-second.keys())
    second_only = sorted(second.keys()-first.keys())
    result = {"method": "SHA-256 dos arquivos com o mesmo caminho relativo nos dois manifestos reabertos e emitidos pelos auditores. O banco é comparado coluna por coluna pela chave primária de cada tabela. Uma captura exploratória presente só na primeira árvore é listada separadamente.",
              "wave_page_audio_evidence":wave_proofs,"required_exports_identical":list(required_exports),
              "primary_files":len(first), "clean_files":len(second), "common_files":len(common),
              "byte_identical":len(common)-len(differences), "by_category":counters, "differences":differences,
              "only_primary":first_only,"only_clean":second_only,"database":tables,"exports":exports,
              "selected_hardware_memory_audio_and_reassembled_banks":physical,"PNG_pixel_comparisons_for_changed_files":png_pixels}
    dump(ROOT/"checkpoints/segunda-construcao.json", result)
    summary = [
        "# Reprodução independente a partir das entradas",
        "A segunda árvore foi construída em uma pasta nova a partir das ROMs, quatro referências musicais auxiliares, ferramentas e configuração distribuídas. Cada execução produziu seu próprio manifesto. O auditor comparou SHA-256 por caminho e confrontou os registros do banco pela chave primária.",
        f"Dos {len(common)} arquivos presentes nas duas bases, {result['byte_identical']} coincidiram byte a byte. A árvore de trabalho contém {len(first_only)} arquivos adicionais e a segunda árvore contém {len(second_only)} arquivos adicionais. Os caminhos e hashes estão no [resultado detalhado](segunda-construcao.json).",
        "| Tabela | Linhas na árvore de trabalho | Linhas na segunda árvore | Linhas com conteúdo idêntico |",
        "|---|---:|---:|---:|"]
    summary.extend("| {} | {} | {} | {} |".format(table, r["primary_rows"], r["clean_rows"], r["equal_rows"]) for table, r in tables.items())
    summary += ["", "| Categoria | Arquivos comuns | SHA-256 idêntico |", "|---|---:|---:|"]
    summary.extend("| {} | {} | {} |".format(k,r["common"],r["identical"]) for k,r in sorted(counters.items()))
    summary += ["", f"Os novos testes de páginas, ondas, arenas e repetição dos pedidos musicais somam {wave_proofs['common']} arquivos nas duas árvores. Os {wave_proofs['identical']} arquivos idênticos foram comparados por SHA-256.",
                "", f"Entre os registros de memória, vídeo bruto, áudio, MIDI, mapas de execução e bancos remontados selecionados pelo auditor, {physical['identical']} de {physical['common']} arquivos repetiram o SHA-256. Entre os PNGs com arquivos diferentes, {png_pixels['RGB_identical']} preservaram os mesmos pixels RGB e {png_pixels['RGB_different']} apresentaram diferença visível na saída do emulador. Os arquivos de RAM e VRAM permitem verificar a cena independentemente da janela do emulador.",
        "", f"Para {png_pixels['RGB_different_with_same_video_hardware']} das {png_pixels['RGB_different']} capturas com diferença visível, as duas construções registraram a mesma VRAM e os mesmos registradores de vídeo no instante correspondente. Os dois caminhos de hardware aparecem ao lado de cada divergência no JSON.",
        "",f"Os {len(required_exports)} relatórios, índices, matrizes e mapas selecionados repetiram o SHA-256. As sete tabelas SQLite repetiram todas as linhas e colunas.",
        "", "Os denominadores acima contam arquivos ou linhas já produzidos. A extensão do conteúdo do jogo ainda por descobrir continua em aberto."]
    write(ROOT/"checkpoints/segunda-construcao.md","\n".join(summary[:1])+"\n\n"+summary[1]+"\n\n"+summary[2]+"\n\n"+"\n".join(summary[3:])+"\n")
    print(result["byte_identical"],"/",result["common_files"],"arquivos coincidentes;",len(differences),"diferentes",flush=True)


if __name__ == "__main__":
    main()
