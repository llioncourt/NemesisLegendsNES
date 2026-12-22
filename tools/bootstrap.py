"""Materializa as ferramentas fixadas. Depois do preparo o pipeline roda offline."""
import concurrent.futures
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import sys
import time
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "vendor"
CACHE = ROOT / "cache" / "downloads"
LOCK = ROOT / "config" / "dependencies.lock.json"
REPOS = {
    "msx-gradius": ("antxiko/Nemesis-disassembly", "b14ff48f8c8013b6f2ce0e489cb8a7a57e1461de"),
    "msx-gradius2": ("antxiko/Nemesis2-disassembly", "a9f3d3d166c317bfe3db4d8e24c318f86ffaf043"),
    "msx-nemesis3": ("antxiko/Nemesis3-disassembly", "58834edd487cb1566705f93ce634ae565d6de89c"),
    "msx-salamander": ("antxiko/Salamander-disassembly", "14c4d48f29cbf4a68f2ca192bf5f4d732d32d361"),
    "nes-gradius": ("Fabulu/Mixup", "314625258387309119e69e37aaf3365197235119"),
    "nes-lifeforce": ("rumbleminze/lifeforce-snes", "25e7d5264a04953c1636ee5cb3fdef40a4b4dc0d")
}

def fetch(url):
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent":"NemesisLegacy-analysis"}), timeout=60) as resp:
                return resp.read()
        except OSError:
            if attempt == 2:
                raise
            time.sleep(attempt + 1)

def install(item):
    name, url, expected = item
    blob = CACHE / (name + ".zip")
    if not blob.exists():
        data = fetch(url)
        blob.write_bytes(data)
    else:
        data = blob.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if expected and digest != expected:
        raise ValueError("SHA-256 divergente em " + name)
    dst = VENDOR / name
    if name.startswith("wheel-"):
        dst = VENDOR / "python" / "packages"
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for f in archive.infolist():
            path = Path(f.filename)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError(f.filename)
            if name in REPOS or name == "openmsx" and len(path.parts) and path.parts[0].lower().startswith("openmsx-"):
                path = Path(*path.parts[1:])
            if f.is_dir() or not path.parts:
                continue
            if name=="nes-gradius" and not (str(path).replace("\\","/").startswith("games/gradius/") or path.name.startswith("LICENSE")):
                continue
            if name=="nes-lifeforce" and path.suffix.lower() in (".sfc",".smc",".nes"):
                continue
            dest = dst / path
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(archive.read(f))
    return {"name":name,"url":url,"sha256":digest,"download_bytes":len(data)}

def main():
    CACHE.mkdir(parents=True,exist_ok=True)
    VENDOR.mkdir(parents=True,exist_ok=True)
    old = {r["name"]:r for r in json.loads(LOCK.read_text(encoding="utf-8"))} if LOCK.exists() else {}
    urls = {k:f"https://codeload.github.com/{repo}/zip/{commit}" for k,(repo,commit) in REPOS.items()}
    urls["python"]="https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip"
    urls["openmsx"]="https://github.com/openMSX/openMSX/releases/download/RELEASE_22_0/openmsx-22.0-windows-vc-x64-bin.zip"
    urls["mesen"]="https://github.com/SourMesen/Mesen2/releases/download/2.1.1/Mesen_2.1.1_Windows.zip"
    urls["sjasmplus"]="https://github.com/z00m128/sjasmplus/releases/download/v1.24.1/sjasmplus-1.24.1.win.zip"
    expected = {k:r["sha256"] for k,r in old.items()}
    for pkg,version in (("pillow","11.3.0"),("numpy","2.2.6"),("py65","1.2.0"),("z80dis","1.0.6")):
        key="wheel-"+pkg
        if key in old:
            urls[key]=old[key]["url"]
            continue
        meta=json.loads(fetch(f"https://pypi.org/pypi/{pkg}/{version}/json"))
        wheel=next((f for f in meta["urls"] if re.search(r"(cp312-cp312-win_amd64|py[23]+(?:\.py3)?-none-any)\.whl$",f["filename"])),None)
        if wheel:
            urls[key]=wheel["url"]
            expected[key]=wheel["digests"]["sha256"]
    jobs=[(k,v,expected.get(k)) for k,v in urls.items()]
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
        pending={ex.submit(install,j):j[0] for j in jobs}
        for task in concurrent.futures.as_completed(pending):
            try:
                row=task.result()
                old[row["name"]]=row
                print(row["name"],row["download_bytes"],flush=True)
            except Exception as exc:
                print("ERRO",pending[task],repr(exc),flush=True)
    LOCK.write_text(json.dumps(sorted(old.values(),key=lambda x:x["name"]),indent=2)+"\n",encoding="utf-8")
    import vendor_patches
    vendor_patches.apply()
    if (VENDOR/"python"/"python312._pth").exists():
        (VENDOR/"python"/"python312._pth").write_text("python312.zip\n.\npackages\n../../tools\n",encoding="ascii")
    return int(any(k not in old for k in urls))

if __name__=="__main__":
    sys.exit(main())
