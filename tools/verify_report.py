"""Valida o relatório, os vínculos locais e, quando disponível, as vistas em navegador."""
from html.parser import HTMLParser
import re
import shutil
import sqlite3
import tempfile
from urllib.parse import unquote,urlsplit
from common import *

class Links(HTMLParser):
    def __init__(self):
        super().__init__();self.targets=[];self.tags={};self.tables=0;self.options=0;self.cards=0
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if a.get("id"):self.tags[a["id"]]=a
        self.targets.extend(a[k] for k in ("href","src") if a.get(k))
        if tag=="tr":self.tables+=1
        if tag=="option":self.options+=1
        if a.get("class")=="card":self.cards+=1

def main():
    out=ROOT/"Comparacao";page=out/"relatorio.html";parser=Links();parser.feed(page.read_text(encoding="utf8"))
    assert all(q in parser.tags for q in ("matriz","resumo","browse","auditoria"))
    sourcepages=[ROOT/"README.md",*sorted(out.glob("*.md")),*(ROOT.glob("Base*/Documentation/*.md"))];checked=0
    for src in [page,*sourcepages]:
        candidates=parser.targets if src==page else re.findall(r"\]\(([^)\s]+)\)",src.read_text(encoding="utf8"))
        for item in candidates:
            target=urlsplit(item)
            if target.scheme or not target.path:continue
            file=(src.parent/unquote(target.path)).resolve();assert file.exists(),(src.name,item);checked+=1
    atlas=out/"atlas-fases.html";maps=read(out/"atlas-fases.json")
    assert len(maps)==31 and "atlas-fases.html" in parser.targets
    for stage in maps:
        for key in ("png","data","collision","progression","validation","tail_png"):
            if stage.get(key):
                assert (ROOT/stage[key]).is_file(),(stage["id"],key)
                checked+=1
    paired=out/"fases-identificadas.html";views=Links();views.feed(paired.read_text("utf8"))
    pairs=read(out/"fases-identificadas.json");groups=len(pairs);plate_count=sum(len(p["nes"]) for p in pairs)
    assert "fases-identificadas.html" in parser.targets and len([t for t in views.targets if t.endswith(".png")])==3*plate_count
    for target in views.targets:
        if target.startswith("#"):continue
        assert (paired.parent/unquote(target)).resolve().is_file(),target
        checked+=1
    binary=next((p for p in [Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"),Path("C:/Program Files/Google/Chrome/Application/chrome.exe")] if p.is_file()),None)
    classic=out/"gradius-nes.html";details=Links();details.feed(classic.read_text(encoding="utf8"))
    assert "gradius-nes.html" in parser.targets and details.tables==28+376
    for uri in details.targets:
        comp=urlsplit(uri)
        if not comp.path:
            assert comp.fragment in details.tags
        else:
            assert (out/unquote(comp.path)).is_file();checked+=1
    tests=[]
    waves=out/"ondas-e-paginas.html";assert waves.name in parser.targets
    page_sources=read(out/"paginas-de-borda.json")["pages"]
    for x in page_sources:
        for k in ("file","physical_file","nametable_file","order_file","trace_file"):
            assert (ROOT/x[k]).is_file();checked+=1
    if binary:
        with tempfile.TemporaryDirectory(dir=ROOT/"cache",prefix="ondas-html-") as prof:
            result=launch([binary,"--headless=new","--disable-gpu","--disable-extensions","--no-first-run","--user-data-dir="+prof,"--dump-dom",waves.as_uri()],timeout=50).decode("utf8",errors="replace")
            assert "1–30 de 6460" in result and result.count(">Examinar</button>")==30
            assert result.count(">CHR e paleta</a>")==42
            tests.append({"view":"ondas e paletas","rows":6460,"pages":42,"visible_wave_rows":30,"engine":binary.name})
        with tempfile.TemporaryDirectory(dir=ROOT/"cache",prefix="cnrom-html-") as prof:
            result=launch([binary,"--headless=new","--disable-gpu","--no-first-run","--disable-extensions","--user-data-dir="+prof,"--dump-dom",classic.as_uri()],timeout=45).decode("utf8",errors="replace")
            assert result.count("<details")==28 and result.count("<tbody>")==28
            tests.append({"view":"atlas CNROM","maps":28,"pages":376,"engine":binary.name})
        for view in ("resumo","matriz","fases","musica","auditoria"):
            with tempfile.TemporaryDirectory(dir=ROOT/"cache",prefix="html-") as prof:
                html=launch([binary,"--headless=new","--disable-gpu","--disable-extensions","--no-first-run","--disable-background-networking","--user-data-dir="+prof,"--allow-file-access-from-files","--virtual-time-budget=2500","--dump-dom",page.as_uri()+"#"+view],timeout=45)
                s=html[html.lower().find(b"<!doctype html"):].decode("utf8",errors="replace");q=Links();q.feed(s)
                assert q.tables>=20 and q.options>=20,(view,len(s),q.tables,q.options)
                tab="browse" if view in ("fases","musica") else view;assert "hidden" not in q.tags[tab],view
                if tab=="browse":assert q.cards>0,view
                tests.append({"view":view,"table_rows":q.tables,"select_options":q.options,"visible_catalog_cards":q.cards,"engine":binary.name})
        with tempfile.TemporaryDirectory(dir=ROOT/"cache",prefix="plates-") as prof:
            result=launch([binary,"--headless=new","--disable-gpu","--no-first-run","--disable-extensions","--user-data-dir="+prof,"--allow-file-access-from-files","--virtual-time-budget=1500","--dump-dom",paired.as_uri()+"#r7"],timeout=45).decode("utf8",errors="replace")
            assert result.count("<details")==plate_count and result.count("<article")==groups and "<main>" in result
            tests.append({"view":"fases identificadas","groups":groups,"comparison_plates":plate_count,"engine":binary.name})
        for axis in ("X+","Y-"):
            record=next(s for s in maps if (s["axis"]=="Y-")==(axis=="Y-"))
            number=len(record["order"]) if axis=="Y-" else 3
            fragment=f"#rom={record['rom']}&fase={record['stage']}&pagina={number}"
            with tempfile.TemporaryDirectory(dir=ROOT/"cache",prefix="atlas-") as prof:
                html=launch([binary,"--headless=new","--disable-gpu","--disable-extensions","--no-first-run","--disable-background-networking","--user-data-dir="+prof,"--allow-file-access-from-files","--virtual-time-budget=2500","--dump-dom",atlas.as_uri()+fragment],timeout=45)
                text=html.decode("utf8",errors="replace");q=Links();q.feed(text)
                assert q.tags["screen"]["data-rendered"]=="true" and q.tags["screen"]["width"]=="256"
                assert f">{number} / {len(record['order'])}</output>" in text
                assert ("disabled" in q.tags["next"])==(number==len(record["order"]))
                assert all("../"+record[k] in q.targets for k in ("png","data","collision","progression","validation"))
                tests.append({"view":"atlas","rom":record["rom"],"stage":record["stage"],"page":number,"axis":axis,"canvas_rendered":True,"engine":binary.name})
    dump(ROOT/"checkpoints/relatorio.json",{"links_checked":checked,"browser_views":tests,"report_sha256":file_sha(page),"atlas_sha256":file_sha(atlas),"js_sha256":file_sha(out/"catalogo.js")})
    print(checked,"links",len(tests),"vistas",flush=True)
if __name__=="__main__":main()
