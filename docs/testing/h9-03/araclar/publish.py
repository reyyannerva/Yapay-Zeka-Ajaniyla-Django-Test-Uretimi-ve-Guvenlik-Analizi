"""H9-03 / #66 — CI kanıt artefaktından ``docs/testing/h9-03/veri/<tur>/`` teslim dizinini üretir.

Kullanım: ``python docs/testing/h9-03/araclar/publish.py <artefakt-kökü> <hedef-dizin>``
(<artefakt-kökü> içinde ``h9-03/`` ve ``kurulum/`` bulunur; ``gh run download <id> -n h9-03-evidence``.)

* Ölçüm dosyaları olduğu gibi kopyalanır; 150 KB'tan büyük metin dosyaları gzip'lenir (içerik değişmez).
* Servis logları yalnızca ``http.request`` DIŞI olaylarla saklanır (durum geçişi, yürütme, sandbox, güvenlik
  olayları). İstemci tarafı istek verisi zaten ``istekler.csv.gz``'dedir; tam loglar CI artefaktında kalır.
* ``eta-analizi.json`` ve ``tablolar.md`` aynı ham veriden üretilir.
* Gizli değer taraması: JWT biçimi, ``Bearer``, ``password=`` ve API anahtarı kalıpları bulunursa yayın durur.
"""
import gzip
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
E2E = Path(__file__).resolve().parents[4] / "e2e" / "h9-03"
KEEP = ["h9-03-ozet.json", "ortam.json", "plan.json", "okuma-ozeti.json", "analizler.json", "ek.json", "llm-stub.json",
        "eta-ornekleri.csv", "kuyruk-ornekleri.csv", "istekler.csv.gz", "kaynaklar.csv", "host.csv",
        "docker-olaylari.json"]
SETUP = ["steps.tsv", "clean-install.json", "services.txt", "images.txt"]
SECRET_RX = re.compile(rb"eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}|Bearer [A-Za-z0-9]|password=|gsk_[A-Za-z0-9]{10,}|"
                       rb"AIza[0-9A-Za-z_-]{20,}")
GZIP_OVER = 150 * 1024


def _scan(data: bytes, name: str) -> None:
    m = SECRET_RX.search(data)
    if m:
        raise SystemExit(f"gizli değer kalıbı bulundu: {name} @ {m.start()} — yayın durduruldu")


def main() -> int:
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    raw = src / "h9-03"
    dst.mkdir(parents=True, exist_ok=True)
    for name in KEEP:
        p = raw / name
        if not p.exists():
            continue
        data = p.read_bytes()
        _scan(gzip.decompress(data) if name.endswith(".gz") else data, name)
        if not name.endswith(".gz") and len(data) > GZIP_OVER:
            (dst / (name + ".gz")).write_bytes(gzip.compress(data, mtime=0))
        else:
            shutil.copyfile(p, dst / name)
    events = []
    for log in sorted((raw / "ham").glob("loglar-*.jsonl.gz")):
        for line in gzip.decompress(log.read_bytes()).decode("utf-8", "replace").splitlines():
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if rec.get("event") != "http.request":
                events.append(line)
    if events:
        body = "\n".join(dict.fromkeys(events)).encode("utf-8") + b"\n"
        _scan(body, "olaylar")
        (dst / "olaylar.jsonl.gz").write_bytes(gzip.compress(body, mtime=0))
    if (src / "kurulum").exists():
        (dst / "kurulum").mkdir(exist_ok=True)
        for name in SETUP:
            p = src / "kurulum" / name
            if p.exists():
                _scan(p.read_bytes(), name)
                shutil.copyfile(p, dst / "kurulum" / name)
    work = dst / "_tmp"
    shutil.copytree(raw, work, dirs_exist_ok=True)
    try:
        if (work / "eta-ornekleri.csv").exists() and (work / "analizler.json").exists():
            subprocess.run([sys.executable, str(E2E / "eta_analysis.py"), str(work)], check=True,
                           stdout=subprocess.DEVNULL)
            shutil.copyfile(work / "eta-analizi.json", dst / "eta-analizi.json")
            tables = subprocess.run([sys.executable, str(HERE / "report_tables.py"), str(work)], check=True,
                                    capture_output=True).stdout
            (dst / "tablolar.md").write_bytes(tables)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print(f"yayınlandı: {dst} ({sum(f.stat().st_size for f in dst.rglob('*') if f.is_file()) // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
