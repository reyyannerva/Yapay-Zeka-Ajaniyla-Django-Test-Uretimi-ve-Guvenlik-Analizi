"""H9-03 / #66 — sandbox stdin (nonce) teslim sondası. worker container'ı İÇİNDE çalışır
(``docker compose exec -T worker python - <json>``).

Amaç: ilk stres turunda (Q-10) aynı anda başlayan iki sandbox yürütmesinde ``collected`` olayının kaybolması
(EXECUTION_COLLECTION_FAILED) için öne sürülen hipotezi doğrudan sınamak: "container, host'un stdin'e yazdığı
nonce'u almadan stdin EOF görüyor; eklenti boş nonce ile olay yazıyor, host hepsini BAD_NONCE ile reddediyor".

Üretimdeki yol aynen kullanılır: ``config.docker_run_argv`` (aynı image, aynı kısıtlar, ``--interactive``) +
``DockerExecutor.start`` (worker → sandbox-gate → socket-proxy → Docker). Container komutu, eklentinin
``_read_nonce`` mantığıyla aynı biçimde ham fd 0'dan satır sonuna kadar okur ve okuduğunu yazar.

İki host davranışı karşılaştırılır:
* ``close_now`` — mevcut ürün davranışı: nonce yazılır, stdin hemen kapatılır.
* ``hold`` — nonce yazılır, stdin container'dan ilk çıktı satırı gelene (ya da süre dolana) kadar açık tutulur.
* ``product`` — ürünün kendi ``SandboxRunner.run`` yolu (düzeltme sonrası: stdin çıktı bitene kadar açık). Container
  nonce'u okur, uzunluk/biçim satırı yazar, 0,5 sn sonra ikinci satır yazar; teslim = iki satırın da gelmesi
  (nonce'un kendisi yazdırılmaz, ürün ``run`` içinde üretir).

Her tur ``k`` container'ı bir bariyerle aynı anda başlatır. Çıktıda gizli değer yoktur (nonce rastgele ve
yalnızca bu sondaya özgüdür; karşılaştırma için yalnızca eşleşti/eşleşmedi yazılır).
"""
import json
import os
import secrets
import shutil
import sys
import tempfile
import threading
import time

sys.path.insert(0, "/app/backend")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from core.sandbox import config, runner  # noqa: E402

SANDBOX = config.SandboxSettings.from_settings()
WORK_ROOT = os.environ["SANDBOX_WORK_ROOT"]
READER = ("import os\n"
          "buf = b''\n"
          "while len(buf) < 80 and not buf.endswith(b'\\n'):\n"
          "    c = os.read(0, 1)\n"
          "    if not c:\n"
          "        break\n"
          "    buf += c\n"
          "print('H903-STDIN ' + buf.decode('ascii', 'ignore').strip(), flush=True)\n")


PRODUCT_READER = ("import os, time\n"
                  "buf = b''\n"
                  "while len(buf) < 80 and not buf.endswith(b'\\n'):\n"
                  "    c = os.read(0, 1)\n"
                  "    if not c:\n"
                  "        break\n"
                  "    buf += c\n"
                  "n = buf.decode('ascii', 'ignore').strip()\n"
                  "ok = len(n) == 32 and all(ch in '0123456789abcdef' for ch in n)\n"
                  "print('H903-STDIN len=%d hex=%s' % (len(n), ok), flush=True)\n"
                  "time.sleep(0.5)\n"
                  "print('H903-END', flush=True)\n")


def one_product(r: runner.SandboxRunner, root: str, run_id: int, barrier: threading.Barrier, out: list) -> None:
    barrier.wait()
    t = time.monotonic()
    try:
        res = r.run(run_id=run_id, workspace_root=root, settings_module="probe", expected=set(),
                    command=["-c", PRODUCT_READER])
        tail = res.output_tail
        first = next((ln for ln in tail if ln.startswith("H903-STDIN ")), None)
        ok = first == "H903-STDIN len=32 hex=True" and "H903-END" in tail
        out.append({"mode": "product", "delivered": ok,
                    "received_len": None if first is None else int(first.split("len=")[1].split()[0]),
                    "end_seen": "H903-END" in tail, "exit_code": res.exit_code,
                    "ms": int((time.monotonic() - t) * 1000), "other_output": []})
    except Exception as exc:  # noqa: BLE001
        out.append({"mode": "product", "delivered": False, "received_len": None, "end_seen": False,
                    "exit_code": None, "ms": int((time.monotonic() - t) * 1000), "other_output": [type(exc).__name__]})


def one(r: runner.SandboxRunner, root: str, run_id: int, mode: str, barrier: threading.Barrier, out: list) -> None:
    nonce = secrets.token_hex(16)
    name = config.container_name(run_id, secrets.token_hex(6))
    argv = config.docker_run_argv(docker=getattr(r.executor, "binary", "docker"), image=SANDBOX.image, name=name,
                                  workspace=root, limits=SANDBOX.limits,
                                  env=config.sandbox_environment(settings_module="probe"), command=["-c", READER])
    barrier.wait()
    t = time.monotonic()
    proc = r.executor.start(argv)
    got, lines = None, []
    closer = None
    try:
        proc.stdin.write((nonce + "\n").encode())
        proc.stdin.flush()
        if mode == "close_now":
            proc.stdin.close()
        else:
            closer = threading.Timer(30, lambda: proc.stdin.close())
            closer.daemon = True
            closer.start()
        for raw in iter(proc.stdout.readline, b""):
            text = raw.decode("utf-8", "replace").rstrip()
            if text.startswith("H903-STDIN "):
                got = text.split(" ", 1)[1] if " " in text else ""
                if mode == "hold":
                    closer.cancel()
                    try:
                        proc.stdin.close()
                    except (OSError, ValueError):
                        pass
            elif text and len(lines) < 5:
                lines.append(text[:200])
        code = proc.wait(timeout=60)
    except Exception as exc:  # noqa: BLE001 — sonda: her hata kayda geçer
        code, lines = None, lines + [f"{type(exc).__name__}"]
    finally:
        if closer:
            closer.cancel()
        r.executor.remove(name)
    out.append({"mode": mode, "delivered": got == nonce, "received_len": None if got is None else len(got),
                "exit_code": code, "ms": int((time.monotonic() - t) * 1000), "other_output": lines})


def main() -> None:
    spec = json.loads(sys.argv[1])
    r = runner.SandboxRunner(SANDBOX)
    root = tempfile.mkdtemp(prefix="tk-run-903-stdin-", dir=WORK_ROOT)
    os.chmod(root, 0o755)
    results = []
    try:
        seq = 0
        for k in spec["concurrency"]:
            for rnd in range(spec["rounds"]):
                for mode in spec["modes"]:
                    barrier = threading.Barrier(k)
                    out: list = []
                    threads = []
                    for _ in range(k):
                        seq += 1
                        if mode == "product":
                            threads.append(threading.Thread(target=one_product,
                                                            args=(r, root, 903_000 + seq, barrier, out)))
                        else:
                            threads.append(threading.Thread(target=one,
                                                            args=(r, root, 903_000 + seq, mode, barrier, out)))
                    for th in threads:
                        th.start()
                    for th in threads:
                        th.join(180)
                    for o in out:
                        results.append({"k": k, "round": rnd + 1, **o})
    finally:
        shutil.rmtree(root, ignore_errors=True)
    leftovers = [n for n in r.executor.list_names() if n.startswith(f"{config.CONTAINER_PREFIX}903")]
    summary = {}
    for res in results:
        key = f"{res['mode']}|k={res['k']}"
        s = summary.setdefault(key, {"containers": 0, "delivered": 0, "empty_stdin": 0, "no_output": 0})
        s["containers"] += 1
        s["delivered"] += res["delivered"]
        s["empty_stdin"] += res["received_len"] == 0
        s["no_output"] += res["received_len"] is None
    print("H903-RESULT " + json.dumps({"summary": summary, "rows": results, "container_leftovers": leftovers}))


if __name__ == "__main__":
    main()
