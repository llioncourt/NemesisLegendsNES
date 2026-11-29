"""Banco dos assets das ROMs ativas e das relações entre as duas plataformas."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile
from common import ROOT


def build(carts,items,matches):
    folder=ROOT/"Comparacao"
    path=folder/"assets-da-rom.sqlite"
    def js(x):return json.dumps(x,ensure_ascii=False,separators=(",",":"),sort_keys=True)
    fp,tmp=tempfile.mkstemp(dir=folder,prefix="assets-sqlite-",suffix=".tmp");os.close(fp)
    try:
        conn=sqlite3.connect(tmp)
        try:
            conn.execute("PRAGMA foreign_keys=ON")
            conn.executescript("""
                CREATE TABLE rom (id TEXT PRIMARY KEY, plataforma TEXT NOT NULL, jogo TEXT NOT NULL, edicao TEXT NOT NULL,
                                  arquivo TEXT NOT NULL, sha256 TEXT UNIQUE NOT NULL);
                CREATE TABLE asset (id TEXT PRIMARY KEY, rom TEXT NOT NULL REFERENCES rom, categoria TEXT NOT NULL,
                                    nome TEXT NOT NULL, funcao TEXT, arquivo TEXT UNIQUE NOT NULL, sha256 TEXT NOT NULL,
                                    origem_json TEXT NOT NULL, detalhes_json TEXT);
                CREATE TABLE correspondencia (id TEXT PRIMARY KEY, elemento TEXT NOT NULL, classe TEXT NOT NULL, confianca TEXT,
                                               evidencia TEXT NOT NULL, detalhes_json TEXT);
                CREATE TABLE membro (correspondencia TEXT REFERENCES correspondencia, asset TEXT REFERENCES asset,
                                     lado TEXT NOT NULL, principal INTEGER NOT NULL CHECK(principal IN (0,1)),
                                     PRIMARY KEY(correspondencia,asset));
                CREATE INDEX asset_por_rom_categoria ON asset(rom,categoria);
                CREATE INDEX membro_por_asset ON membro(asset);
                CREATE VIEW pares AS SELECT c.id,c.elemento,c.classe,c.confianca,m.asset AS msx,n.asset AS nes,c.evidencia
                    FROM correspondencia c JOIN membro m ON m.correspondencia=c.id AND m.lado='MSX' AND m.principal=1
                    JOIN membro n ON n.correspondencia=c.id AND n.lado='NES' AND n.principal=1;
                CREATE VIEW estado_por_asset AS SELECT a.id,a.rom,a.categoria,
                    COALESCE((SELECT group_concat(classe,',') FROM (SELECT DISTINCT c.classe FROM membro m
                    JOIN correspondencia c ON c.id=m.correspondencia WHERE m.asset=a.id ORDER BY c.classe)),'UNCERTAIN') AS classes
                    FROM asset a;
            """)
            with conn:
                conn.executemany("INSERT INTO rom VALUES (?,?,?,?,?,?)",
                    ((r["id"],r["platform"],r["game"],r["name"],r["rom"],r["sha256"]) for r in carts.values()))
                conn.executemany("INSERT INTO asset VALUES (?,?,?,?,?,?,?,?,?)",
                    ((a["id"],a["rom"],a["category"],a["name"],a["role"],a["file"],a["sha256"],js(a["source"]),js(a.get("details",{}))) for a in items))
                for m in matches:
                    # O mesmo par pode conservar mais de uma frase musical, em posições nativas diferentes.
                    ident=hashlib.sha256(js([m["msx"],m["nes"],m["label"],m["detail"].get("MSX_first_note"),m["detail"].get("NES_first_note"),m["detail"].get("MSX_channel_index"),m["detail"].get("NES_channel_index"),m["detail"].get("scope"),m["detail"].get("line"),m["evidence"]]).encode()).hexdigest()
                    conn.execute("INSERT INTO correspondencia VALUES (?,?,?,?,?,?)",(ident,m["label"],m["classification"],m["confidence"],m["evidence"],js(m["detail"])))
                    for side in ("msx","nes"):
                        ids=list(dict.fromkeys([m[side],*m["detail"].get(side+"_aliases",[])]))
                        conn.executemany("INSERT INTO membro VALUES (?,?,?,?)",((ident,v,side.upper(),int(j==0)) for j,v in enumerate(ids)))
            assert conn.execute("PRAGMA integrity_check").fetchone()[0]=="ok" and not conn.execute("PRAGMA foreign_key_check").fetchall()
            assert conn.execute("SELECT count(*) FROM pares").fetchone()[0]==len(matches)
            assert conn.execute("SELECT count(*) FROM estado_por_asset").fetchone()[0]==len(items)
        finally:conn.close()
        os.replace(tmp,path)
    finally:
        Path(tmp).unlink(missing_ok=True)

