#!/usr/bin/env python3
"""H9-03 / #66 — kontrollü stres testi ve performans analizi (çalışan Docker Compose yığınına karşı).

Yalnızca standart kütüphane kullanır; yük üreticisi bu dosyadaki iş parçacıklı istemcidir (gerekçe: rapor §2.2).
Plan ``plan.json``'dadır ve ölçümlerden önce sabitlenmiştir. Betik yalnızca yerel yığını hedefler (``safe_target``):
``127.0.0.1``/``localhost`` dışındaki her adres reddedilir. Gerçek kullanıcı verisine dokunulmaz (``h903_`` önekli
sentetik hesaplar); bulut LLM sağlayıcılarına çağrı yapılmaz (yüksek yük RULE_BASED; LLM ölçümü yerel Ollama ve
container içi stub ile). Token'lar yalnızca bellekte tutulur, hiçbir çıktıya yazılmaz.

Aşamalar (her biri ayrı adım olarak ``h9-03-ozet.json``'a yazılır; bir aşamanın hatası diğerlerini durdurmaz):
  ENV   ortam ve sürümler · SET hesaplar/yüklemeler · PIPE tek analiz taban çizgisi · Q eşzamanlı analiz kuyruğu
  CON   aynı kullanıcı/aynı proje/kontrollü hata · SBX yük altında sandbox sınırları · RST worker yeniden başlatma
  R     okuma yükü (1/5/10/25/50) · S bekleme süresiz stres · MIX karma akış · RL hız sınırı · REP raporlar
  LLM   gerçek Ollama (soğuk/sıcak/eşzamanlı) · STUB container içi stub karşılaştırma · REC toparlanma · INT bütünlük

Kullanım (Compose proje dizininde, yığın ayaktayken):
  python e2e/h9-03/run.py --base http://127.0.0.1:28080 --out <dizin> [--profile full|smoke|probe]
"""
from __future__ import annotations

import argparse
import csv
import gzip
import http.client
import importlib.util
import io
import json
import os
import platform
import random
import secrets
import socket
import subprocess
import sys
import threading
import time
import traceback
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load("h903_metrics", HERE / "metrics.py")
vc = _load("verify_compose", ROOT / "e2e/h8-01/verify_compose.py")

SAFE_HOSTS = {"127.0.0.1", "localhost", "::1"}
SECTIONS = ["ANALYSIS_SUMMARY", "SECURITY_FINDINGS"]
TERMINAL = {"GENERATED", "COMPLETED", "FAILED", "CANCELLED"}


def utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def safe_target(base: str) -> tuple[str, int]:
    """Yük yalnızca yerel yığına: http, loopback ana makine, yol yok. Aksi hâlde çalışma durdurulur."""
    u = urlsplit(base)
    if u.scheme != "http" or (u.hostname or "") not in SAFE_HOSTS or u.path not in ("", "/") or u.query:
        raise SystemExit(f"Güvenli hedef değil (yalnızca http://127.0.0.1:<port>): {base!r}")
    return u.hostname, u.port or 80


# ============================================================================================ HTTP istemcisi
class Conn:
    """Sanal kullanıcı başına kalıcı HTTP/1.1 bağlantısı (tarayıcı gibi keep-alive). Yalnızca GET, yeniden
    kullanılan bağlantı sunucu tarafından kapatılmışsa BİR kez yeniden denenir (RFC 9110 idempotent yeniden deneme);
    bu durum ``keepalive_retries`` ile sayılır. Gecikme ilk denemenin başlangıcından ölçülür. İdempotent olmayan
    istekler (POST...) yeniden denenmez; bunun yerine bağlantı ``POST_IDLE_REOPEN_S``'den uzun boşta kaldıysa istekten
    önce yeni bağlantı açılır (sunucunun kapattığı keep-alive bağlantısına POST gönderilmez)."""

    POST_IDLE_REOPEN_S = 1.0

    def __init__(self, host: str, port: int, timeout: float):
        self.host, self.port, self.timeout = host, port, timeout
        self.c: http.client.HTTPConnection | None = None
        self.used = False
        self.keepalive_retries = 0
        self.last_used = 0.0

    def _open(self):
        self.c = http.client.HTTPConnection(self.host, self.port, timeout=self.timeout)
        self.used = False

    def close(self):
        if self.c:
            try:
                self.c.close()
            except OSError:
                pass
        self.c = None

    def request(self, method: str, path: str, token: str | None = None, body: bytes | None = None,
                ctype: str | None = None) -> tuple[int, bytes, str | None, dict]:
        headers = {"Accept": "application/json", "Connection": "keep-alive"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if ctype:
            headers["Content-Type"] = ctype
        if method != "GET" and self.c is not None and time.monotonic() - self.last_used > self.POST_IDLE_REOPEN_S:
            self.close()
        for attempt in (0, 1):
            if self.c is None:
                self._open()
            reused = self.used
            try:
                self.c.request(method, path, body=body, headers=headers)
                r = self.c.getresponse()
                data = r.read()
                self.used = True
                self.last_used = time.monotonic()
                hdr = {k.lower(): v for k, v in r.getheaders()}
                if hdr.get("connection", "").lower() == "close":
                    self.close()
                return r.status, data, None, hdr
            except socket.timeout:
                self.close()
                return 0, b"", "timeout", {}
            except (http.client.RemoteDisconnected, ConnectionResetError, BrokenPipeError) as exc:
                self.close()
                if attempt == 0 and reused and method == "GET":
                    self.keepalive_retries += 1
                    continue
                return 0, b"", type(exc).__name__, {}
            except OSError as exc:
                self.close()
                return 0, b"", type(exc).__name__, {}
        return 0, b"", "retry_exhausted", {}

    def json(self, method: str, path: str, token: str | None = None, payload=None) -> tuple[int, object]:
        body = json.dumps(payload).encode() if payload is not None else None
        status, data, err, _ = self.request(method, path, token, body, "application/json" if body else None)
        try:
            return status, json.loads(data or b"null")
        except ValueError:
            return status, None


# ============================================================================================ yığın erişimi
def sh(*args: str, timeout: int = 120, stdin: str | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(list(args), input=stdin, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, env={**os.environ, **(env or {})})


def compose(*args: str, timeout: int = 300, stdin: str | None = None, env: dict | None = None):
    return sh("docker", "compose", *args, timeout=timeout, stdin=stdin, env=env)


def ops(service: str, op: str, args: dict, *, timeout: int = 600, env: dict | None = None) -> dict:
    """``container_ops.py``'yi ``service`` container'ında çalıştırır; ``H903-RESULT`` satırını döndürür."""
    src = (HERE / "container_ops.py").read_text(encoding="utf-8")
    extra = {"TK_H903_ARGS": json.dumps(args), **(env or {})}
    flags = []
    for k in extra:
        flags += ["-e", k]
    res = compose("exec", "-T", *flags, service, "python", "-", op, timeout=timeout, stdin=src, env=extra)
    line = next((ln for ln in res.stdout.splitlines() if ln.startswith("H903-RESULT ")), None)
    if not line:
        raise RuntimeError(f"container_ops {op} sonuç vermedi: {res.stderr.strip()[-600:]}")
    return json.loads(line.split(" ", 1)[1])


def sandbox_driver(*args: str, timeout: int = 300) -> dict:
    """H8-05 sürücüsü (``e2e/h8-05/worker_driver.py`` + ``sandbox_probe.py``) üretimdeki sandbox yolundan."""
    src = (ROOT / "e2e/h8-05/worker_driver.py").read_text(encoding="utf-8")
    probe = (ROOT / "e2e/h8-05/sandbox_probe.py").read_text(encoding="utf-8")
    i = src.index("if __name__")
    program = src[:i] + "PROBE_SOURCE = " + repr(probe) + "\n\n\n" + src[i:]
    res = compose("exec", "-T", "worker", "python", "-", *args, timeout=timeout, stdin=program)
    line = next((ln for ln in res.stdout.splitlines() if ln.startswith("H805-RESULT ")), None)
    if not line:
        raise RuntimeError(f"sandbox sürücüsü sonuç vermedi ({args}): {res.stderr.strip()[-500:]}")
    return json.loads(line.split(" ", 1)[1])


def compose_containers() -> dict[str, dict]:
    """Servis → {name, id}. ``docker compose ps`` JSON çıktısı (satır başına bir nesne veya dizi)."""
    res = compose("ps", "-a", "--format", "json")
    text = res.stdout.strip()
    items = json.loads(text) if text.startswith("[") else [json.loads(ln) for ln in text.splitlines() if ln.strip()]
    return {i["Service"]: {"name": i["Name"], "id": i["ID"], "state": i.get("State")} for i in items}


def inspect_state(names: list[str]) -> dict:
    if not names:
        return {}
    res = sh("docker", "inspect", *names)
    out = {}
    for c in json.loads(res.stdout or "[]"):
        hc = c.get("HostConfig", {})
        out[c["Name"].lstrip("/")] = {"restart_count": c.get("RestartCount"), "oom_killed": c["State"].get("OOMKilled"),
                                      "started_at": c["State"].get("StartedAt"), "status": c["State"].get("Status"),
                                      "mem_limit_bytes": hc.get("Memory") or None, "nano_cpus": hc.get("NanoCpus") or None,
                                      "pids_limit": hc.get("PidsLimit") or None}
    return out


def redis_llen() -> int | None:
    res = compose("exec", "-T", "redis", "sh", "-c", 'REDISCLI_AUTH="$REDIS_PASSWORD" redis-cli -n 0 llen celery',
                  timeout=30)
    try:
        return int(res.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return None


# ============================================================================================ rapor
class Report:
    def __init__(self, out: Path, meta: dict):
        self.out = out
        self.data = {"report": "H9-03 kontrollü stres ve performans analizi", "issue": "#66", **meta,
                     "started_utc": utc(), "steps": []}
        self.lock = threading.Lock()

    def step(self, sid: str, title: str, ok: bool, observed) -> bool:
        with self.lock:
            self.data["steps"].append({"id": sid, "title": title, "result": "PASS" if ok else "FAIL",
                                       "observed": observed, "utc": utc()})
        print(f"[{'PASS' if ok else 'FAIL'}] {sid} {title}: {json.dumps(observed, ensure_ascii=False, default=str)[:400]}",
              flush=True)
        return ok

    def finish(self) -> int:
        steps = self.data["steps"]
        self.data["finished_utc"] = utc()
        self.data["summary"] = {"total": len(steps), "passed": sum(s["result"] == "PASS" for s in steps)}
        write_json(self.out / "h9-03-ozet.json", self.data)
        print(f"{self.data['summary']['passed']}/{len(steps)} PASS -> {self.out / 'h9-03-ozet.json'}", flush=True)
        return 0 if self.data["summary"]["passed"] == len(steps) else 1


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")


# ============================================================================================ kaynak örnekleyici
class Sampler(threading.Thread):
    """``docker stats --no-stream`` + host /proc örnekleri (zaman damgalı). Durdurma koşullarını da izler.

    CPU % = ``docker stats`` değeri: bir çekirdeğin yüzdesi (4 çekirdekte üst sınır %400). Kısa ömürlü sandbox
    container'ları örnek anına denk gelmezse kaçabilir; onların sayısı/süresi ayrıca Docker olaylarından alınır."""

    def __init__(self, svc_of: dict[str, str], limits: dict[str, int | None], stop_cfg: dict):
        super().__init__(daemon=True)
        self.svc_of, self.limits, self.stop_cfg = svc_of, limits, stop_cfg
        self.rows: list[dict] = []
        self.host: list[dict] = []
        self.phase = "init"
        self.halt = threading.Event()
        self.breach: list[dict] = []

    def run(self):
        while not self.halt.is_set():
            ts = time.time()
            try:
                res = sh("docker", "stats", "--no-stream", "--format", "{{json .}}", timeout=30)
                for ln in res.stdout.splitlines():
                    try:
                        d = json.loads(ln)
                    except ValueError:
                        continue
                    name = d.get("Name", "")
                    svc = self.svc_of.get(name) or ("sandbox" if name.startswith("testkalkan-run-") else None)
                    if svc is None:
                        continue
                    used_txt, _, _ = (d.get("MemUsage") or "").partition("/")
                    used = M.parse_size(used_txt)
                    net_in, _, net_out = (d.get("NetIO") or "").partition("/")
                    blk_in, _, blk_out = (d.get("BlockIO") or "").partition("/")
                    limit = self.limits.get(svc)
                    row = {"ts": round(ts, 3), "phase": self.phase, "service": svc, "container": name,
                           "cpu_pct": M.parse_pct(d.get("CPUPerc", "")), "mem_bytes": used,
                           "mem_limit_bytes": limit, "mem_limit_fraction": round(used / limit, 4) if (used and limit) else None,
                           "net_rx_bytes": M.parse_size(net_in), "net_tx_bytes": M.parse_size(net_out),
                           "blk_read_bytes": M.parse_size(blk_in), "blk_write_bytes": M.parse_size(blk_out),
                           "pids": int(d["PIDs"]) if str(d.get("PIDs", "")).isdigit() else None}
                    self.rows.append(row)
                    frac = row["mem_limit_fraction"]
                    if svc != "sandbox" and frac and frac > self.stop_cfg["container_mem_limit_max_fraction"]:
                        self.breach.append({"ts": ts, "kind": "container_mem", "service": svc, "fraction": frac})
                h = host_snapshot()
                h.update({"ts": round(ts, 3), "phase": self.phase, "generator_cpu_s": round(time.process_time(), 3)})
                self.host.append(h)
                if h.get("mem_available_fraction") is not None and \
                        h["mem_available_fraction"] < self.stop_cfg["host_mem_available_min_fraction"]:
                    self.breach.append({"ts": ts, "kind": "host_mem", "fraction": h["mem_available_fraction"]})
            except Exception as exc:  # noqa: BLE001 — örnekleyici hatası kaydedilir, yük durmaz
                self.host.append({"ts": round(ts, 3), "phase": self.phase, "sampler_error": type(exc).__name__})
            self.halt.wait(1.0)


def host_snapshot() -> dict:
    out = {}
    try:
        load = Path("/proc/loadavg").read_text().split()
        out["load1"] = float(load[0])
        mem = {ln.split(":")[0]: int(ln.split()[1]) * 1024 for ln in Path("/proc/meminfo").read_text().splitlines()
               if ln.split(":")[0] in ("MemTotal", "MemAvailable")}
        out["mem_total_bytes"], out["mem_available_bytes"] = mem.get("MemTotal"), mem.get("MemAvailable")
        out["mem_available_fraction"] = round(mem["MemAvailable"] / mem["MemTotal"], 4)
        cpu = Path("/proc/stat").read_text().splitlines()[0].split()[1:]
        vals = [int(x) for x in cpu]
        out["cpu_total_jiffies"], out["cpu_idle_jiffies"] = sum(vals), vals[3] + vals[4]
    except (OSError, ValueError, IndexError, KeyError):
        pass
    return out


# ============================================================================================ deney
class Experiment:
    def __init__(self, args):
        self.args = args
        self.plan = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))
        if args.profile == "smoke":
            self._smoke()
        self.host, self.port = safe_target(args.base)
        self.out = Path(args.out).resolve()
        (self.out / "ham").mkdir(parents=True, exist_ok=True)
        self.rng = random.Random(self.plan["seed"])
        self.stamp = secrets.token_hex(3)
        self.rep = Report(self.out, {"profile": args.profile, "plan_version": self.plan["plan_version"]})
        self.requests: list[dict] = []
        self.req_lock = threading.Lock()
        self.runs_meta: dict[int, dict] = {}  # run_id → {phase, level, account}
        self.run_rows: dict[int, dict] = {}
        self.eta_samples: list[dict] = []
        self.queue_samples: list[dict] = []
        self.accounts: list[dict] = []
        self.special: dict[str, dict] = {}
        self.tokens: dict[str, str] = {}
        self.read_summary: list[dict] = []
        self.stopped_levels: list[dict] = []
        self.extra: dict = {}
        self.t0 = time.perf_counter()
        self.wall0 = time.time()

    def _smoke(self):
        p = self.plan
        p["accounts"] = 6
        p["read_load"].update(levels=[1, 5], repetitions=1, warmup_s=2, measure_s=5, cooldown_s=1)
        p["stress"].update(levels=[5], measure_s=5, warmup_s=1)
        p["analysis_queue"]["levels"] = [1, 5]
        p["analysis_queue"]["eta_watch_runs"] = 2
        p["baseline_pipeline_repetitions"] = 1
        p["same_project_concurrent_requests"] = 4
        p["worker_restart_level"] = 3
        p["sandbox_under_load"]["analyses"] = 3
        p["stdin_probe"].update(concurrency=[1, 2], rounds=2)
        p["rate_limit"]["background_readers"] = 2
        p["reports"]["users"] = 2
        p["llm_real"]["warm"] = [{"method": "HYBRID", "repetitions": 1}]
        p["llm_real"]["concurrent_pair"]["analyses"] = 0
        p["llm_stub"]["repetitions"] = 1
        p["mixed"].update(readers=3, analysts=2, duration_s=15)

    # ------------------------------------------------------------------ yardımcılar
    def conn(self) -> Conn:
        return Conn(self.host, self.port, self.plan["read_load"]["request_timeout_s"])

    def record(self, **row):
        with self.req_lock:
            self.requests.append(row)

    def phase(self, name: str):
        self.sampler.phase = name
        print(f"\n===== {name} ({utc()})", flush=True)

    def guarded(self, sid: str, title: str, fn):
        try:
            fn()
        except Exception as exc:  # noqa: BLE001 — aşama hatası kayıt altına alınır; diğer aşamalar sürer
            self.rep.step(sid, f"{title} (aşama hatası)", False,
                          {"exception": type(exc).__name__, "message": str(exc)[:500],
                           "trace": traceback.format_exc()[-1500:]})

    def mint(self, names: list[str]):
        self.tokens.update(ops("backend", "mint", {"usernames": names})["tokens"])

    def tok(self, acct: dict) -> str:
        return self.tokens[acct["username"]]

    def upload_project(self, c: Conn, acct: dict, data: bytes, name: str, refs: bool = True) -> dict:
        body, ctype = vc.multipart({"name": name}, "archive", "destek_api.zip", data)
        t = time.perf_counter()
        status, raw, err, _ = c.request("POST", "/api/projects/", self.tok(acct), body, ctype)
        lat = (time.perf_counter() - t) * 1000
        self.record(phase="setup", level=None, rep=None, vu=None, endpoint="project_upload", method="POST",
                    t_rel_s=round(t - self.t0, 3), latency_ms=round(lat, 2), status=status, error=err,
                    outcome=M.classify(status, expected_ok=(201,), error=err), in_window=True)
        proj = json.loads(raw or b"{}") if status == 201 else {}
        if status != 201 or proj.get("validation_status") != "VALID":
            return {"error": status, "validation": proj.get("validation_status")}
        posted = 0
        if refs:
            for r in json.loads(vc.REFERENCE.read_text(encoding="utf-8")):
                s, _ = c.json("POST", "/api/reference-requirements/", self.tok(acct), {**r, "project": proj["id"]})
                posted += s == 201
        return {"project": proj["id"], "refs": posted}

    def start_run(self, c: Conn, acct: dict, project: int, method: str = "RULE_BASED", *, phase: str, level=None,
                  provider: str | None = None, model: str | None = None, fallback: bool = True) -> dict:
        payload = {"project": project, "method": method, "fallback_enabled": fallback}
        if provider:
            payload.update(llm_provider=provider, llm_model=model)
        t = time.perf_counter()
        wall = time.time()
        status, body = c.json("POST", "/api/analysis-runs/", self.tok(acct), payload)
        lat = (time.perf_counter() - t) * 1000
        self.record(phase=phase, level=level, rep=None, vu=acct["username"], endpoint="analysis_create", method="POST",
                    t_rel_s=round(t - self.t0, 3), latency_ms=round(lat, 2), status=status, error=None,
                    outcome=M.classify(status, expected_ok=(201,), expected_other=(409,)), in_window=True)
        out = {"status": status, "latency_ms": round(lat, 2), "posted_wall": wall, "account": acct["username"],
               "body_code": (body or {}).get("code") if isinstance(body, dict) else None}
        if status == 201:
            rid = body["id"]
            out["run"] = rid
            self.runs_meta[rid] = {"phase": phase, "level": level, "account": acct["username"], "method": method}
        return out

    def wait_runs(self, items: list[dict], *, phase: str, level=None, timeout: float | None = None,
                  poll_s: float = 3.0, eta_watch: int = 0) -> dict:
        """Her kaydı kendi sahibinin token'ıyla (arayüz gibi ~3 sn aralıkla) sorgular; ``eta_watch`` kayıt 0,5 sn
        aralıkla izlenir (ilerleme/ETA örnekleri). Dönüş: run → son durum, boşalma süresi."""
        timeout = timeout or self.plan["analysis_queue"]["drain_timeout_s"]
        pending = {it["run"]: it for it in items if it.get("run")}
        final: dict[int, str] = {}
        watch = set(list(pending)[:eta_watch])
        started = time.perf_counter()
        c = self.conn()
        acct_by = {a["username"]: a for a in self.accounts + list(self.special.values())}
        last_poll: dict[int, float] = {}
        gen_since: dict[int, float] = {}
        last_llen = 0.0
        while pending and time.perf_counter() - started < timeout:
            now = time.perf_counter()
            for rid, it in list(pending.items()):
                interval = self.plan["analysis_queue"]["eta_poll_interval_s"] if rid in watch else poll_s
                if now - last_poll.get(rid, 0) < interval:
                    continue
                last_poll[rid] = now
                t = time.perf_counter()
                status, body = c.json("GET", f"/api/analysis-runs/{rid}/", self.tok(acct_by[it["account"]]))
                lat = (time.perf_counter() - t) * 1000
                self.record(phase=phase, level=level, rep=None, vu=it["account"], endpoint="run_poll", method="GET",
                            t_rel_s=round(t - self.t0, 3), latency_ms=round(lat, 2), status=status, error=None,
                            outcome=M.classify(status), in_window=True)
                if status == 401:
                    # Erişim token'ı 15 dk yaşar; uzun süren (gerçek LLM) bekleyişlerde sahibi için yeniden üretilir.
                    # Bu bir hız sınırı atlatma değildir: aynı kullanıcı, aynı kayıt (arayüzün token yenilemesi gibi).
                    self.mint([it["account"]])
                    continue
                if status != 200 or not isinstance(body, dict):
                    continue
                st = body.get("status")
                if rid in watch:
                    ex = body.get("execution") or {}
                    counts = ex.get("counts") or {}
                    total = sum(counts.values()) if counts else None
                    done = sum(v for k, v in counts.items() if k not in ("PENDING", "RUNNING")) if counts else None
                    self.eta_samples.append({"phase": phase, "level": level, "run": rid, "ts": round(time.time(), 3),
                                             "status": st, "exec_state": ex.get("state"), "done": done, "total": total,
                                             "percent": ex.get("percent"), "eta_seconds": ex.get("eta_seconds"),
                                             "poll_latency_ms": round(lat, 2)})
                if st == "GENERATED":
                    # Otomatik yürütmede GENERATED geçicidir; yürütme başlamadan ≥10 sn kalırsa terminal sayılır.
                    if (body.get("execution") or {}).get("state") in ("QUEUED", "RUNNING", "SCANNING"):
                        gen_since.pop(rid, None)
                        continue
                    if now - gen_since.setdefault(rid, now) < 10:
                        continue
                if st in TERMINAL:
                    final[rid] = st
                    pending.pop(rid)
            if (phase.startswith(("Q", "RST", "SBX"))) and time.perf_counter() - last_llen >= 2.0:
                last_llen = time.perf_counter()
                self.queue_samples.append({"phase": phase, "level": level, "ts": round(time.time(), 3),
                                           "redis_llen": redis_llen(), "pending_runs": len(pending)})
            time.sleep(0.2)
        c.close()
        return {"final": final, "timed_out": sorted(pending), "drain_s": round(time.perf_counter() - started, 2)}

    def fetch_runs(self, ids: list[int]) -> dict:
        if not ids:
            return {}
        rows = ops("backend", "runs", {"ids": ids})["runs"]
        for k, v in rows.items():
            self.run_rows[int(k)] = v
        return {int(k): v for k, v in rows.items()}

    # ------------------------------------------------------------------ aşamalar
    def env(self):
        self.phase("ENV")
        res = {}
        res["host"] = {"platform": platform.platform(), "machine": platform.machine(), "python": sys.version.split()[0],
                       "cpu_count": os.cpu_count(),
                       "cpu_affinity": len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None}
        try:
            cpuinfo = Path("/proc/cpuinfo").read_text()
            res["host"]["cpu_model"] = next((ln.split(":", 1)[1].strip() for ln in cpuinfo.splitlines()
                                             if ln.startswith("model name")), None)
        except OSError:
            res["host"]["cpu_model"] = None
        res["host"].update({k: v for k, v in host_snapshot().items() if k.startswith("mem_total")})
        res["docker"] = sh("docker", "version", "--format", "{{json .}}").stdout.strip()[:2000]
        res["docker_compose"] = sh("docker", "compose", "version", "--short").stdout.strip()
        res["git_commit"] = sh("git", "rev-parse", "HEAD").stdout.strip()
        res["git_commit_short"] = res["git_commit"][:7]
        ci = {k: os.environ.get(k) for k in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_SHA", "GITHUB_HEAD_REF",
                                             "RUNNER_OS", "RUNNER_ARCH", "RUNNER_NAME")}
        try:
            event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
            ci["pr_head_sha"] = (event.get("pull_request") or {}).get("head", {}).get("sha")
        except (KeyError, OSError, ValueError):
            ci["pr_head_sha"] = None
        res["ci"] = ci
        res["started_utc"] = utc()
        pg = compose("exec", "-T", "postgres", "sh", "-c",
                     'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "select version()"')
        res["postgres"] = pg.stdout.strip()
        res["redis"] = compose("exec", "-T", "redis", "redis-server", "--version").stdout.strip()
        code = ("import django,celery,sys,runpy;c=runpy.run_path('/app/backend/docker/gunicorn.conf.py');"
                "print(sys.version.split()[0],django.get_version(),celery.__version__,c['workers'],c['threads'],"
                "c['timeout'],c.get('worker_class','sync'))")
        b = compose("exec", "-T", "backend", "python", "-c", code).stdout.strip().split()
        res["backend"] = dict(zip(["python", "django", "celery", "gunicorn_workers", "gunicorn_threads",
                                   "gunicorn_timeout_s", "gunicorn_worker_class"], b))
        code = ("import os,json,sys;sys.path.insert(0,'/app/backend');os.environ.setdefault('DJANGO_SETTINGS_MODULE',"
                "'config.settings');import django;django.setup();from django.conf import settings as s;"
                "from core.sandbox.config import SandboxSettings as S;x=S.from_settings();"
                "print(json.dumps({'celery_concurrency':os.environ.get('CELERY_CONCURRENCY'),"
                "'prefetch_multiplier':getattr(s,'CELERY_WORKER_PREFETCH_MULTIPLIER',4),"
                "'acks_late':s.CELERY_TASK_ACKS_LATE,'soft_time_limit_s':s.CELERY_TASK_SOFT_TIME_LIMIT,"
                "'time_limit_s':s.CELERY_TASK_TIME_LIMIT,'sandbox_limits':x.limits.as_dict(),"
                "'sandbox_total_timeout_s':os.environ.get('SANDBOX_TOTAL_TIMEOUT_S'),"
                "'sandbox_per_test_timeout_s':os.environ.get('SANDBOX_PER_TEST_TIMEOUT_S'),"
                "'llm_request_timeout_s':s.LLM_REQUEST_TIMEOUT,'ollama_model':s.LLM_PROVIDERS['ollama']['model'],"
                "'throttle_rates':s.REST_FRAMEWORK['DEFAULT_THROTTLE_RATES'],"
                "'groq_key_configured':bool(s.LLM_PROVIDERS['groq']['api_key']),"
                "'gemini_key_configured':bool(s.LLM_PROVIDERS['gemini']['api_key'])},default=str))")
        w = compose("exec", "-T", "worker", "python", "-c", code)
        try:
            res["worker"] = json.loads(w.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            res["worker"] = {"error": w.stderr.strip()[-400:]}
        res["ollama"] = compose("exec", "-T", "ollama", "ollama", "--version").stdout.strip()
        res["containers"] = inspect_state([c["name"] for c in self.containers.values()])
        res["load_generator"] = {"tool": "e2e/h9-03/run.py (standart kütüphane, iş parçacığı başına kalıcı HTTP/1.1)",
                                 "python": sys.version.split()[0], "same_host_as_target": True}
        res["target"] = {"base": self.args.base, "path": "nginx (frontend) → gunicorn (backend)"}
        self.extra["env"] = res
        write_json(self.out / "ortam.json", res)
        ok = bool(res["git_commit"]) and bool(res["postgres"]) and "gunicorn_workers" in res["backend"] \
            and isinstance(res["worker"], dict) and "sandbox_limits" in res["worker"]
        self.rep.step("ENV-01", "Test ortamı, sürümler, Docker kaynak sınırları ve servis yapılandırması kaydedildi",
                      ok, {"commit": res["git_commit_short"], "cpu": res["host"].get("cpu_model"),
                           "cpus": res["host"]["cpu_count"], "mem_total": res["host"].get("mem_total_bytes"),
                           "compose": res["docker_compose"], "backend": res["backend"],
                           "worker": {k: res["worker"].get(k) for k in ("celery_concurrency", "sandbox_limits")}
                           if isinstance(res["worker"], dict) else res["worker"]})
        keys = res["worker"].get("groq_key_configured") is False and res["worker"].get("gemini_key_configured") is False
        self.rep.step("ENV-02", "Harici kota koruması: Groq/Gemini anahtarı yığında tanımlı değil; hedef yalnızca "
                      "yerel loopback", keys and self.host in SAFE_HOSTS,
                      {"groq_key": res["worker"].get("groq_key_configured"),
                       "gemini_key": res["worker"].get("gemini_key_configured"), "target_host": self.host})

    def setup(self):
        self.phase("SET")
        n = self.plan["accounts"]
        names = [f"h903_u{i:02d}_{self.stamp}" for i in range(n)]
        special = {k: f"h903_{k}_{self.stamp}" for k in ("base", "multi", "same", "fail", "rl", "stub",
                                                          "llm1", "llm2", "llm3")}
        self.rl_password = secrets.token_urlsafe(18)
        res = ops("backend", "provision", {"usernames": names + list(special.values()), "password_user": special["rl"]},
                  env={"TK_H903_PASSWORD": self.rl_password})
        self.tokens.update(res["tokens"])
        self.accounts = [{"username": u} for u in names]
        self.special = {k: {"username": v} for k, v in special.items()}
        data = vc.zip_fixture()
        broken = no_endpoint_zip()
        t = time.perf_counter()

        def up(acct):
            c = self.conn()
            try:
                return acct, self.upload_project(c, acct, data, f"h903-{acct['username'][-9:]}")
            finally:
                c.close()
        targets = self.accounts + [self.special[k] for k in ("base", "same", "stub", "llm1", "llm2", "llm3")]
        with ThreadPoolExecutor(10) as ex:
            results = list(ex.map(up, targets))
        for acct, r in results:
            acct["project"] = r.get("project")
            acct["refs"] = r.get("refs")
        c = self.conn()
        multi = self.special["multi"]
        multi["projects"] = [self.upload_project(c, multi, data, f"h903-multi-{i}").get("project") for i in range(
            self.plan["same_user_projects"])]
        fail = self.special["fail"]
        fail["project"] = self.upload_project(c, fail, broken, "h903-endpoint-yok").get("project")
        c.close()
        expected_refs = len(json.loads(vc.REFERENCE.read_text(encoding="utf-8")))
        ok = all(a.get("project") and a.get("refs") == expected_refs for a in targets) and all(multi["projects"])
        self.rep.step("SET-01", "Sentetik hesaplar (kullanılamaz parola, JWT yalnızca bellekte) ve kontrollü "
                      "destek_api projeleri yüklendi (10 eşzamanlı yükleme)", ok,
                      {"accounts": len(targets) + 3, "projects": sum(1 for a in targets if a.get("project")),
                       "refs_per_project": expected_refs, "upload_wall_s": round(time.perf_counter() - t, 2),
                       "no_endpoint_project": fail.get("project")})

    def baseline_pipeline(self):
        self.phase("PIPE")
        acct, c = self.special["base"], self.conn()
        ids = []
        for i in range(self.plan["baseline_pipeline_repetitions"]):
            r = self.start_run(c, acct, acct["project"], phase="PIPE", level=1)
            w = self.wait_runs([r], phase="PIPE", level=1, poll_s=1.0)
            if r.get("run"):
                ids.append(r["run"])
            if w["timed_out"]:
                break
        c.close()
        rows = self.fetch_runs(ids)
        ok = len(rows) == self.plan["baseline_pipeline_repetitions"] and all(
            v["status"] == "COMPLETED" and v["timings"].get("ast_ms") is not None and v["execution"].get("wall_ms")
            is not None for v in rows.values())
        self.rep.step("PIPE-01", "Tek analiz taban çizgisi (yük yok): AST, üretim, doğrulama, kayıt, sandbox hazırlığı, "
                      "yürütme ve güvenlik analizi süreleri ölçüldü", ok,
                      {"runs": ids, "timings": {k: v["timings"] for k, v in rows.items()},
                       "execution": {k: {x: v["execution"].get(x) for x in ("prepare_ms", "wall_ms", "security_ms")}
                                     for k, v in rows.items()}})

    def burst(self, accts: list[dict], *, phase: str, level, method="RULE_BASED", project_key="project",
              **kw) -> list[dict]:
        """Hesaplar aynı anda analiz başlatır (bariyerle eşzamanlı POST)."""
        barrier = threading.Barrier(len(accts))

        def go(acct):
            c = self.conn()
            try:
                barrier.wait(timeout=60)
                return self.start_run(c, acct, acct[project_key], method, phase=phase, level=level, **kw)
            finally:
                c.close()
        with ThreadPoolExecutor(len(accts)) as ex:
            return list(ex.map(go, accts))

    def queue_levels(self):
        cfg = self.plan["analysis_queue"]
        baseline_tests = None
        for level in cfg["levels"]:
            self.phase(f"Q{level}")
            accts = self.accounts[:level]
            self.mint([a["username"] for a in accts])
            starts = self.burst(accts, phase=f"Q{level}", level=level)
            accepted = [s for s in starts if s.get("run")]
            eta = cfg["eta_watch_runs"] if level >= 25 or level == cfg["levels"][-1] else 0
            w = self.wait_runs(accepted, phase=f"Q{level}", level=level, eta_watch=eta)
            ids = [s["run"] for s in accepted]
            rows = self.fetch_runs(ids)
            integ = ops("backend", "integrity", {"owners": {str(s["run"]): s["account"] for s in accepted}})
            tests = sorted({v["tests_total"] for v in rows.values()})
            execs = sorted({json.dumps(v["executions_by_status"], sort_keys=True) for v in rows.values()})
            if baseline_tests is None and tests:
                baseline_tests = tests[0]
            statuses = {k: sum(1 for v in rows.values() if v["status"] == k) for k in {v["status"] for v in rows.values()}}
            ok = (len(accepted) == level and not w["timed_out"] and statuses.get("COMPLETED") == level
                  and integ["missing_runs"] == [] and integ["active_runs"] == [] and integ["wrong_owner"] == []
                  and integ["duplicate_task_ids_in_set"] == 0 and integ["duplicate_execution_rows"] == 0
                  and integ["open_execution_rows"] == 0 and integ["completed_with_missing_executions"] == []
                  and integ["null_task_ids_started"] == [] and integ["tests_linked_to_foreign_endpoint"] == 0
                  and len(tests) == 1 and len(execs) == 1)
            self.rep.step(f"Q-{level:02d}", f"{level} farklı kullanıcının eşzamanlı RULE_BASED analizi (worker "
                          "kapasitesini aşan kuyruk): hepsi kabul edildi, kayıp/yinelenen/eksik kayıt ve sahiplik "
                          "karışması yok, sonuçlar tek koşuyla aynı", ok,
                          {"accepted": len(accepted), "post_status": sorted({s["status"] for s in starts}),
                           "final_status": statuses, "client_drain_s": w["drain_s"], "timed_out": w["timed_out"],
                           "tests_per_run": tests, "executions_by_status_variants": [json.loads(e) for e in execs],
                           "integrity": integ,
                           "failure_detail": {k: v.get("failure_detail") for k, v in rows.items()
                                              if v.get("failure_detail")}})
            if w["timed_out"]:
                self.stopped_levels.append({"phase": "Q", "level": level, "reason": "queue_drain_timeout"})
                break
        # Kullanıcı izolasyonu: hesap i, hesap j'nin analizini göremez (404).
        last = [r for r in self.run_rows.values() if self.runs_meta.get(r["id"], {}).get("phase", "").startswith("Q")]
        by_owner = {}
        for r in last:
            by_owner.setdefault(r["owner"], r["id"])
        owners = list(by_owner)
        c = self.conn()
        checks = []
        for i in range(min(10, len(owners) - 1)):
            a, b = owners[i], owners[(i + 1) % len(owners)]
            for path in (f"/api/analysis-runs/{by_owner[b]}/", f"/api/analysis-runs/{by_owner[b]}/executions/"):
                s, _ = c.json("GET", path, self.tokens[a])
                checks.append(s)
        c.close()
        self.rep.step("Q-ISO", "Yük sonrası kullanıcı izolasyonu: başka kullanıcının analizine ve yürütmelerine "
                      "erişim 404", bool(checks) and all(s == 404 for s in checks),
                      {"checks": len(checks), "statuses": sorted(set(checks))})

    def concurrency_cases(self):
        self.phase("CON")
        c = self.conn()
        multi = self.special["multi"]
        self.mint([multi["username"], self.special["same"]["username"], self.special["fail"]["username"]]
                  + [a["username"] for a in self.accounts[:4]])
        barrier = threading.Barrier(len(multi["projects"]))

        def go(pid):
            cc = self.conn()
            try:
                barrier.wait(timeout=60)
                return self.start_run(cc, multi, pid, phase="CON-multi")
            finally:
                cc.close()
        with ThreadPoolExecutor(len(multi["projects"])) as ex:
            starts = list(ex.map(go, multi["projects"]))
        w = self.wait_runs(starts, phase="CON-multi", poll_s=1.0)
        rows = self.fetch_runs([s["run"] for s in starts if s.get("run")])
        self.rep.step("CON-01", "Aynı kullanıcının farklı projelerdeki eşzamanlı analizleri: hepsi kabul edildi ve "
                      "tamamlandı", all(s["status"] == 201 for s in starts)
                      and all(v["status"] == "COMPLETED" for v in rows.values()) and len(rows) == len(starts),
                      {"post": [s["status"] for s in starts], "final": {k: v["status"] for k, v in rows.items()},
                       "drain_s": w["drain_s"]})

        same = self.special["same"]
        n = self.plan["same_project_concurrent_requests"]
        barrier = threading.Barrier(n)

        def go_same(_):
            cc = self.conn()
            try:
                barrier.wait(timeout=60)
                return self.start_run(cc, same, same["project"], phase="CON-same")
            finally:
                cc.close()
        with ThreadPoolExecutor(n) as ex:
            starts = list(ex.map(go_same, range(n)))
        created = [s for s in starts if s["status"] == 201]
        w = self.wait_runs(created, phase="CON-same", poll_s=1.0)
        s_list, runs_list = c.json("GET", f"/api/analysis-runs/?project={same['project']}", self.tok(same))
        items = runs_list if isinstance(runs_list, list) else (runs_list or {}).get("results", [])
        self.rep.step("CON-02", f"Aynı projeye {n} eşzamanlı analiz isteği: tam olarak bir 201, diğerleri 409 "
                      "(eşzamanlı çalışma kısıtı korunuyor); tek kayıt tamamlandı",
                      len(created) == 1 and sum(1 for s in starts if s["status"] == 409) == n - 1
                      and len(items) == 1 and list(w["final"].values()) == ["COMPLETED"],
                      {"statuses": sorted(s["status"] for s in starts), "codes": sorted({str(s["body_code"]) for s in starts}),
                       "runs_for_project": len(items), "final": w["final"]})

        fail = self.special["fail"]
        if not fail.get("project"):
            self.rep.step("CON-03", "Kontrollü görev hatası: endpoint içermeyen proje yüklenemedi (uygulanamaz)",
                          False, {"project": None})
        else:
            group = [dict(a, _p=a["project"]) for a in self.accounts[:4]] + [dict(fail, _p=fail["project"])]
            starts = self.burst(group, phase="CON-fail", level=5, project_key="_p")
            w = self.wait_runs(starts, phase="CON-fail", poll_s=1.0)
            rows = self.fetch_runs([s["run"] for s in starts if s.get("run")])
            frow = next((v for v in rows.values() if v["owner"] == fail["username"]), {})
            others = [v for v in rows.values() if v["owner"] != fail["username"]]
            self.rep.step("CON-03", "Kontrollü görev hatası (endpoint içermeyen proje → AST_NO_ENDPOINTS) eşzamanlı analizler "
                          "arasında: hatalı kayıt sınıflandırılmış koda sahip FAILED, diğerleri etkilenmeden COMPLETED",
                          frow.get("status") == "FAILED" and frow.get("error_code") not in ("", None, "TASK_ERROR")
                          and len(others) == 4 and all(v["status"] == "COMPLETED" for v in others),
                          {"failed_run": {k: frow.get(k) for k in ("id", "status", "error_code")},
                           "others": [v["status"] for v in others], "drain_s": w["drain_s"]})
        c.close()

    def stdin_probe(self):
        """Q-10 kök neden sondası: üretim ``docker run`` argv'si ve kapı yolu ile eşzamanlı başlatılan container'lara
        nonce'un stdin üzerinden teslim oranı; mevcut ürün kipi (``product_mode``) ve alternatif kip yan yana."""
        cfg = self.plan["stdin_probe"]
        self.phase("SBX-STDIN")
        src = (HERE / "stdin_probe.py").read_text(encoding="utf-8")
        spec = {k: cfg[k] for k in ("concurrency", "rounds", "modes")}
        res = compose("exec", "-T", "worker", "python", "-", json.dumps(spec), timeout=1800, stdin=src)
        line = next((ln for ln in res.stdout.splitlines() if ln.startswith("H903-RESULT ")), None)
        if not line:
            raise RuntimeError(f"stdin sondası sonuç vermedi: {res.stderr.strip()[-600:]}")
        data = json.loads(line.split(" ", 1)[1])
        self.extra["stdin_probe"] = data
        prod = {k: v for k, v in data["summary"].items() if k.startswith(cfg["product_mode"] + "|")}
        lost = sum(v["containers"] - v["delivered"] for v in prod.values())
        self.rep.step("SBX-02", f"Eşzamanlı sandbox başlangıcında nonce'un stdin ile teslimi (ürün kipi: "
                      f"{cfg['product_mode']}): her container nonce'u almalı", lost == 0
                      and not data["container_leftovers"],
                      {"summary": data["summary"], "lost_in_product_mode": lost,
                       "container_leftovers": data["container_leftovers"]})

    def sandbox_under_load(self):
        self.phase("SBX")
        cfg = self.plan["sandbox_under_load"]
        accts = self.accounts[:cfg["analyses"]]
        self.mint([a["username"] for a in accts])
        probes: dict = {}

        def run_probes():
            for mode in cfg["probes"]:
                timeout = str(cfg["sleep_timeout_s"]) if mode == "sleep" else "120"
                try:
                    probes[mode] = sandbox_driver("sandbox", mode, timeout)
                except Exception as exc:  # noqa: BLE001
                    probes[mode] = {"error": str(exc)[:300]}
        th = threading.Thread(target=run_probes)
        th.start()
        starts = self.burst(accts, phase="SBX", level=len(accts))
        w = self.wait_runs(starts, phase="SBX")
        th.join(timeout=600)
        rows = self.fetch_runs([s["run"] for s in starts if s.get("run")])
        mem, slow, pr = probes.get("memory", {}), probes.get("sleep", {}), probes.get("probe", {})
        p = (pr.get("probe") or {})
        flood = p.get("pid_flood", {})
        limits_ok = (p.get("cgroup", {}).get("memory.max") == str(768 * 1024 * 1024)
                     and p.get("cgroup", {}).get("pids.max") == "256" and p.get("cgroup", {}).get("cpu.max") ==
                     "100000 100000" and flood.get("stopped_by") == "EAGAIN" and flood.get("forked", 9999) < 256)
        mem_ok = mem.get("exit_code") == 137 and (mem.get("evidence") or {}).get("oom_killed") is True
        slow_ok = (slow.get("evidence") or {}).get("host_killed") is True and (slow.get("wall_s") or 99) < 40
        clean = all(not d.get("container_leftovers") and not d.get("workspace_left") for d in (mem, slow, pr) if d)
        tests = sorted({v["tests_total"] for v in rows.values()})
        ok_runs = len(rows) == len(accts) and all(v["status"] == "COMPLETED" for v in rows.values()) and len(tests) == 1
        self.rep.step("SBX-01", "Yük altında sandbox sınırları: bellek aşımı OOM (137), süre aşımı host tarafından "
                      "öldürüldü, PID/CPU/bellek cgroup sınırları uygulandı, container/çalışma alanı temizlendi; aynı "
                      "anda koşan analizler etkilenmedi", mem_ok and slow_ok and limits_ok and clean and ok_runs,
                      {"memory": {k: mem.get(k) for k in ("exit_code", "wall_s", "container_leftovers", "workspace_left")}
                       | {"oom_killed": (mem.get("evidence") or {}).get("oom_killed")},
                       "sleep": {k: slow.get(k) for k in ("exit_code", "wall_s", "container_leftovers", "workspace_left")}
                       | {"host_killed": (slow.get("evidence") or {}).get("host_killed")},
                       "probe": {"cgroup": p.get("cgroup"), "pid_flood": flood},
                       "analyses": {k: v["status"] for k, v in rows.items()}, "tests_per_run": tests,
                       "drain_s": w["drain_s"], "timed_out": w["timed_out"],
                       "errors": {k: v.get("error") for k, v in probes.items() if v.get("error")}})

    def worker_restart(self):
        self.phase("RST")
        level = self.plan["worker_restart_level"]
        accts = self.accounts[:level]
        self.mint([a["username"] for a in accts])
        starts = self.burst(accts, phase="RST", level=level)
        time.sleep(self.plan["worker_restart_after_s"])
        t = time.perf_counter()
        res = compose("restart", "worker", timeout=180)
        restart_s = round(time.perf_counter() - t, 2)
        healthy = False
        for _ in range(60):
            st = compose("ps", "--format", "json", "worker").stdout
            if '"Health":"healthy"' in st.replace(" ", ""):
                healthy = True
                break
            time.sleep(2)
        w = self.wait_runs(starts, phase="RST", level=level)
        ids = [s["run"] for s in starts if s.get("run")]
        rows = self.fetch_runs(ids)
        integ = ops("backend", "integrity", {"owners": {str(s["run"]): s["account"] for s in starts if s.get("run")}})
        statuses = {}
        for v in rows.values():
            key = v["status"] + (f":{v['error_code']}" if v["error_code"] else "")
            statuses[key] = statuses.get(key, 0) + 1
        ok = (res.returncode == 0 and len(ids) == level and not w["timed_out"] and integ["active_runs"] == []
              and integ["missing_runs"] == [] and integ["duplicate_execution_rows"] == 0
              and integ["open_execution_rows"] == 0 and integ["completed_with_missing_executions"] == []
              and all(v["status"] in ("COMPLETED", "FAILED") for v in rows.values())
              and all(v["error_code"] for v in rows.values() if v["status"] == "FAILED"))
        self.rep.step("RST-01", f"Kuyrukta {level} analiz varken worker kontrollü yeniden başlatıldı (SIGTERM, sıcak "
                      "kapanış): kabul edilen görev kaybolmadı, yinelenen/açık kayıt yok, her kayıt terminal durumda",
                      ok, {"restart_rc": res.returncode, "restart_s": restart_s, "healthy_after": healthy,
                           "final": statuses, "max_attempt": max([v["max_attempt"] for v in rows.values()] or [0]),
                           "drain_s": w["drain_s"], "integrity": integ})

    def read_level(self, phase: str, level: int, rep: int, cfg: dict, pool: list[dict] | None = None) -> dict:
        pool = pool or self.accounts
        accts = [pool[i % len(pool)] for i in range(level)]
        eps = cfg.get("endpoints") or self.plan["read_load"]["endpoints"]
        names = list(eps)
        weights = [eps[n]["weight"] for n in names]
        run_of = {a["username"]: a.get("run") for a in pool}
        warm, measure = cfg["warmup_s"], cfg["measure_s"]
        start = time.perf_counter() + 0.5
        w_end, t_end = start + warm, start + warm + measure
        lo, hi = cfg["think_time_s"]
        rows: list[dict] = []
        lock = threading.Lock()
        conns = []
        seed_base = self.plan["seed"] * 100_000 + level * 100 + rep

        def vu(i, acct):
            rng = random.Random(seed_base * 1000 + i)
            c = self.conn()
            conns.append(c)
            tok = self.tok(acct)
            local = []
            while time.perf_counter() < start:
                time.sleep(0.01)
            while time.perf_counter() < t_end and not self.abort.is_set():
                ep = rng.choices(names, weights)[0]
                path = eps[ep]["path"].format(project=acct["project"], run=run_of[acct["username"]])
                t = time.perf_counter()
                status, _, err, _ = c.request("GET", path, tok)
                lat = (time.perf_counter() - t) * 1000
                local.append({"phase": phase, "level": level, "rep": rep, "vu": i, "endpoint": ep, "method": "GET",
                              "t_rel_s": round(t - self.t0, 3), "latency_ms": round(lat, 2), "status": status,
                              "error": err, "outcome": M.classify(status, error=err), "in_window": w_end <= t < t_end})
                if hi > 0:
                    time.sleep(min(rng.uniform(lo, hi), max(0.0, t_end - time.perf_counter())))
            c.close()
            with lock:
                rows.extend(local)
        cpu0, wall0 = time.process_time(), time.perf_counter()
        ths = [threading.Thread(target=vu, args=(i, a)) for i, a in enumerate(accts)]
        for th in ths:
            th.start()
        for th in ths:
            th.join()
        gen_cpu = time.process_time() - cpu0
        wall = time.perf_counter() - wall0
        with self.req_lock:
            self.requests.extend(rows)
        in_win = [r for r in rows if r["in_window"]]
        s = M.summarize(in_win, measure)
        s.update({"phase": phase, "level": level, "rep": rep, "think_time_s": cfg["think_time_s"],
                  "generator_cpu_cores": round(gen_cpu / wall, 3) if wall else None,
                  "keepalive_retries": sum(c.keepalive_retries for c in conns),
                  "per_endpoint": {ep: M.summarize([r for r in in_win if r["endpoint"] == ep], measure)
                                   for ep in names}})
        self.read_summary.append(s)
        time.sleep(cfg["cooldown_s"])
        return s

    def read_load(self, key: str = "read_load", phase_prefix: str = "R"):
        cfg = self.plan[key]
        for a in self.accounts:
            if not a.get("run"):
                a["run"] = next((r["id"] for r in sorted(self.run_rows.values(), key=lambda x: -x["id"])
                                 if r["owner"] == a["username"] and r["status"] == "COMPLETED"), None)
        missing = [a["username"] for a in self.accounts if not a.get("run")]
        if missing:
            raise RuntimeError(f"tamamlanmış analizi olmayan hesap: {len(missing)}")
        limit = self.plan["stop_conditions"]["unexpected_error_rate_max"]
        for level in cfg["levels"]:
            if self.abort.is_set():
                break
            per_rep = []
            breached = False
            n_breach = len(self.sampler.breach)
            for rep in range(1, cfg["repetitions"] + 1):
                self.mint([a["username"] for a in self.accounts[:level]])
                self.phase(f"{phase_prefix}{level}-r{rep}")
                s = self.read_level(f"{phase_prefix}{level}", level, rep, cfg)
                per_rep.append(s)
                if (s["unexpected_error_rate"] or 0) > limit or len(self.sampler.breach) > n_breach:
                    breached = True
                    break
            pooled = [r for r in self.requests if r["phase"] == f"{phase_prefix}{level}" and r["in_window"]]
            agg = M.summarize(pooled, cfg["measure_s"] * len(per_rep))
            agg["p95_across_reps"] = M.rep_variability(per_rep, ("latency_ms", "p95"))
            agg["throughput_across_reps"] = M.rep_variability(per_rep, ("throughput_rps",))
            agg["mean_across_reps"] = M.rep_variability(per_rep, ("latency_ms", "mean"))
            agg.update({"phase": f"{phase_prefix}{level}", "level": level, "rep": "pooled", "reps": len(per_rep)})
            self.read_summary.append(agg)
            ok = not breached and agg["unexpected"] == 0
            title = (f"Okuma yükü {level} eşzamanlı kullanıcı × {len(per_rep)} tekrar (ısınma {cfg['warmup_s']} sn, "
                     f"ölçüm {cfg['measure_s']} sn, bekleme {cfg['think_time_s']} sn)" if key == "read_load" else
                     f"Bekleme süresiz stres {level} eşzamanlı kullanıcı (ölçüm {cfg['measure_s']} sn, tek tekrar)")
            self.rep.step(f"{phase_prefix}-{level:02d}", title + ": beklenmeyen hata yok", ok,
                          {"requests": agg["requests"], "rps": agg["throughput_rps"], "latency_ms": agg["latency_ms"],
                           "p95_reps": agg["p95_across_reps"]["values"], "unexpected": agg["unexpected"],
                           "http_5xx": agg["http_5xx"], "timeouts": agg["timeouts"], "http_429": agg["http_429"],
                           "generator_cpu_cores": [r["generator_cpu_cores"] for r in per_rep],
                           "breach": self.sampler.breach[n_breach:][:3]})
            if breached:
                new = self.sampler.breach[n_breach:]
                self.stopped_levels.append({"phase": phase_prefix, "level": level,
                                            "reason": "resource" if new else "unexpected_error_rate",
                                            "detail": new[:3]})
                break

    def mixed(self):
        cfg = self.plan["mixed"]
        self.phase("MIX")
        readers = self.accounts[:cfg["readers"]]
        analysts = self.accounts[cfg["readers"]:cfg["readers"] + cfg["analysts"]]
        self.mint([a["username"] for a in readers + analysts])
        stop_at = time.perf_counter() + cfg["duration_s"]
        done_runs: list[int] = []
        lock = threading.Lock()

        def analyst(acct):
            c = self.conn()
            while time.perf_counter() < stop_at:
                r = self.start_run(c, acct, acct["project"], phase="MIX", level=cfg["analysts"])
                if not r.get("run"):
                    time.sleep(cfg["analyst_poll_s"])
                    continue
                self.wait_runs([r], phase="MIX", level=cfg["analysts"], poll_s=cfg["analyst_poll_s"], timeout=600)
                for path, ep in ((f"/api/analysis-runs/{r['run']}/executions/", "executions"),
                                 (f"/api/analysis-runs/{r['run']}/findings/", "findings"),
                                 (f"/api/generated-tests/?analysis_run={r['run']}", "generated_tests")):
                    t = time.perf_counter()
                    s, _, err, _ = c.request("GET", path, self.tok(acct))
                    self.record(phase="MIX", level=cfg["analysts"], rep=1, vu=acct["username"], endpoint=f"analyst_{ep}",
                                method="GET", t_rel_s=round(t - self.t0, 3), latency_ms=round((time.perf_counter() - t) * 1000, 2),
                                status=s, error=err, outcome=M.classify(s, error=err), in_window=True)
                with lock:
                    done_runs.append(r["run"])
            c.close()
        rcfg = dict(self.plan["read_load"], warmup_s=0, measure_s=cfg["duration_s"], cooldown_s=0)
        th = [threading.Thread(target=analyst, args=(a,)) for a in analysts]
        for t in th:
            t.start()
        s = self.read_level("MIX-read", len(readers), 1, rcfg, readers)
        for t in th:
            t.join(timeout=900)
        rows = self.fetch_runs(done_runs)
        polls = [r for r in self.requests if r["phase"] == "MIX" and r["endpoint"] == "run_poll"]
        self.rep.step("MIX-01", f"Karma akış ({cfg['readers']} okuyucu + {cfg['analysts']} analiz başlatıp arayüz gibi "
                      f"{cfg['analyst_poll_s']} sn aralıkla izleyen kullanıcı, {cfg['duration_s']} sn): okuma ve izleme "
                      "isteklerinde beklenmeyen hata yok, başlatılan analizler tamamlandı",
                      s["unexpected"] == 0 and bool(rows) and all(v["status"] == "COMPLETED" for v in rows.values())
                      and all(p["outcome"] == "ok" for p in polls),
                      {"read": {k: s[k] for k in ("requests", "throughput_rps", "latency_ms", "unexpected")},
                       "analyses_completed": sum(1 for v in rows.values() if v["status"] == "COMPLETED"),
                       "analyses": len(rows), "poll_latency_ms": M.latency_stats([p["latency_ms"] for p in polls])})

    def rate_limit(self):
        cfg = self.plan["rate_limit"]
        self.phase("RL")
        readers = self.accounts[:cfg["background_readers"]]
        self.mint([a["username"] for a in readers])
        res = {}

        def burst():
            time.sleep(3)
            c = self.conn()
            out = []
            for _ in range(cfg["login_attempts"]):
                t = time.perf_counter()
                s, data, err, hdr = c.request("POST", "/api/auth/login/", None, json.dumps(
                    {"username": self.special["rl"]["username"], "password": self.rl_password}).encode(),
                                              "application/json")
                lat = (time.perf_counter() - t) * 1000
                out.append({"status": s, "retry_after": hdr.get("retry-after"), "latency_ms": round(lat, 2)})
                self.record(phase="RL", level=None, rep=None, vu="rl", endpoint="auth_login", method="POST",
                            t_rel_s=round(t - self.t0, 3), latency_ms=round(lat, 2), status=s, error=err,
                            outcome=M.classify(s, expected_other=(429,), error=err), in_window=True)
            c.close()
            res["attempts"] = out
        th = threading.Thread(target=burst)
        th.start()
        rcfg = dict(self.plan["read_load"], warmup_s=0, measure_s=20, cooldown_s=0)
        s = self.read_level("RL-read", len(readers), 1, rcfg, readers)
        th.join()
        att = res.get("attempts", [])
        codes = [a["status"] for a in att]
        first429 = codes.index(429) if 429 in codes else None
        ok = (first429 is not None and all(c == 200 for c in codes[:first429]) and all(c == 429 for c in codes[first429:])
              and all(a["retry_after"] for a in att if a["status"] == 429) and s["unexpected"] == 0
              and not any(c >= 500 or c == 0 for c in codes))
        self.rep.step("RL-01", "Giriş hız sınırı yük altında (ürün varsayılanı 10/dk, IP/kullanıcı/token rotasyonu "
                      "yok): sınır aşımı 429 + Retry-After ile reddedildi (sistem hatası değil); arka plandaki okuyucular "
                      "etkilenmedi", ok, {"codes": codes, "first_429_at": first429,
                                          "retry_after": sorted({a["retry_after"] for a in att if a["retry_after"]}),
                                          "background": {k: s[k] for k in ("requests", "unexpected", "latency_ms")}})

    def reports(self):
        cfg = self.plan["reports"]
        self.phase("REP")
        accts = self.accounts[:cfg["users"]]
        self.mint([a["username"] for a in accts])
        out = []
        lock = threading.Lock()
        barrier = threading.Barrier(len(accts))

        def go(acct):
            c = self.conn()
            barrier.wait(timeout=60)
            for fmt in cfg["formats"]:
                t = time.perf_counter()
                s, body = c.json("POST", f"/api/analysis-runs/{acct['run']}/reports/", self.tok(acct),
                                 {"format": fmt, "sections": SECTIONS})
                lat = (time.perf_counter() - t) * 1000
                self.record(phase="REP", level=len(accts), rep=None, vu=acct["username"], endpoint=f"report_{fmt}",
                            method="POST", t_rel_s=round(t - self.t0, 3), latency_ms=round(lat, 2), status=s,
                            error=None, outcome=M.classify(s, expected_ok=(201,)), in_window=True)
                size = None
                if s == 201:
                    t2 = time.perf_counter()
                    s2, data, err, _ = c.request("GET", f"/api/reports/{body['id']}/download/", self.tok(acct))
                    size = len(data)
                    self.record(phase="REP", level=len(accts), rep=None, vu=acct["username"],
                                endpoint=f"report_{fmt}_download", method="GET", t_rel_s=round(t2 - self.t0, 3),
                                latency_ms=round((time.perf_counter() - t2) * 1000, 2), status=s2, error=err,
                                outcome=M.classify(s2, error=err), in_window=True)
                with lock:
                    out.append({"format": fmt, "status": s, "latency_ms": round(lat, 2), "bytes": size})
            c.close()
        with ThreadPoolExecutor(len(accts)) as ex:
            list(ex.map(go, accts))
        by = {f: M.latency_stats([o["latency_ms"] for o in out if o["format"] == f and o["status"] == 201])
              for f in cfg["formats"]}
        dl = [r for r in self.requests if r["phase"] == "REP" and r["endpoint"].endswith("_download")]
        self.rep.step("REP-01", f"{len(accts)} kullanıcı aynı anda PDF ve JSON rapor üretti: hepsi 201, indirmeler 200 "
                      "ve boş değil", all(o["status"] == 201 and o["bytes"] for o in out) and len(out) ==
                      len(accts) * len(cfg["formats"]) and all(d["status"] == 200 for d in dl),
                      {"latency_ms": by, "bytes": {f: sorted(o["bytes"] or 0 for o in out if o["format"] == f)[:1]
                                                    for f in cfg["formats"]}})

    def llm_real(self):
        cfg = self.plan["llm_real"]
        self.phase("LLM")
        model = self.extra["env"]["worker"]["ollama_model"]
        accts = [self.special[k] for k in ("llm1", "llm2", "llm3")]
        self.mint([a["username"] for a in accts])
        c = self.conn()
        s, opts = c.json("GET", "/api/analysis-runs/generation-options/", self.tok(accts[0]))
        ollama = next((p for p in (opts or {}).get("providers", []) if str(p.get("provider")).upper() == "OLLAMA"), None)
        stop = compose("exec", "-T", "ollama", "ollama", "stop", model, timeout=60)
        ps = compose("exec", "-T", "ollama", "ollama", "ps", timeout=60).stdout
        cold_ok = stop.returncode == 0 and model not in ps
        plan_items = [("cold", it["method"], 1) for it in cfg["cold"]] + \
                     [("warm", it["method"], it["repetitions"]) for it in cfg["warm"]]
        ids = []
        labels = {}
        for kind, method, reps in plan_items:
            for _ in range(reps):
                self.phase(f"LLM-{kind}-{method}")
                self.mint([accts[0]["username"]])
                r = self.start_run(c, accts[0], accts[0]["project"], method, phase=f"LLM-{kind}", provider="OLLAMA",
                                   model=model, fallback=cfg["fallback_enabled"])
                self.wait_runs([r], phase=f"LLM-{kind}", poll_s=2.0, timeout=900)
                if r.get("run"):
                    ids.append(r["run"])
                    labels[r["run"]] = kind
        pair = cfg["concurrent_pair"]["analyses"]
        if pair:
            self.phase("LLM-pair")
            group = accts[1:1 + pair]
            self.mint([a["username"] for a in group])
            starts = self.burst(group, phase="LLM-pair", level=pair, method=cfg["concurrent_pair"]["method"],
                                provider="OLLAMA", model=model, fallback=cfg["fallback_enabled"])
            self.wait_runs(starts, phase="LLM-pair", poll_s=2.0, timeout=1200)
            for st in starts:
                if st.get("run"):
                    ids.append(st["run"])
                    labels[st["run"]] = "concurrent"
        c.close()
        rows = self.fetch_runs(ids)
        for rid, kind in labels.items():
            if rid in self.run_rows:
                self.run_rows[rid]["llm_label"] = kind
        calls = [cl for v in rows.values() for cl in v["llm_calls"]]
        planned = sum(n for _, _, n in plan_items) + pair
        real = (len(ids) == planned and all(v["status"] == "COMPLETED" for v in rows.values()) and len(rows) == len(ids)
                and calls
                and all(cl["provider"] == "OLLAMA" and cl["model"] == model and cl["status"] == "SUCCESS" for cl in calls)
                and all(v["generation"]["fallback_applied"] is False and v["generation"]["method_used"] == v["method"]
                        and v["generation"]["model_used"] == model for v in rows.values()))
        self.rep.step("LLM-01", "Gerçek Ollama ölçümü (soğuk yükleme ayrı, sıcak tekrarlar, eşzamanlı çift; fallback "
                      "kapalı): her çağrı gerçek ve başarılı, istenen/kullanılan model aynı, fallback yok",
                      bool(real) and cold_ok and ollama is not None,
                      {"model": model, "options_ollama": ollama, "cold_unload_rc": stop.returncode, "unloaded": cold_ok,
                       "runs": {k: {"label": labels.get(k), "method": v["method"], "status": v["status"],
                                    "timings": v["timings"], "calls": len(v["llm_calls"]),
                                    "fallback": v["generation"]["fallback_applied"]} for k, v in rows.items()},
                       "llm_calls_total": len(calls), "planned_runs": planned, "started_runs": len(ids)})

    def stub(self):
        cfg = self.plan["llm_stub"]
        self.phase("STUB")
        res = ops("worker", "stub_bench", {"project_id": self.special["stub"]["project"], "reps": cfg["repetitions"],
                                           "latencies_s": cfg["latencies_s"]}, timeout=900)
        self.extra["stub_bench"] = res
        write_json(self.out / "llm-stub.json", res)
        rows = res["rows"]
        ok = bool(rows) and all(r["generated"] > 0 and not r["fallback_applied"] and r["method_used"] == r["method"]
                                for r in rows)
        self.rep.step("STUB-01", "Groq yerine container içi STUB istemci (gerçek çağrı değil) ile üç yöntemin üretim "
                      "hattı süresi; aynı AST girdisi", ok,
                      {"model_label": res["model_label"], "ast_ms": res["ast_ms"],
                       "rows": [{k: r[k] for k in ("method", "stub_latency_s", "rep", "generation_ms", "validation_ms",
                                                   "llm_calls", "generated")} for r in rows]})

    def recovery(self):
        self.phase("REC-idle")
        time.sleep(20)
        llen = redis_llen()
        integ_all = ops("backend", "integrity", {"owners": {str(k): v["account"] for k, v in self.runs_meta.items()}})
        leftovers = [n for n in sh("docker", "ps", "-a", "--format", "{{.Names}}").stdout.split()
                     if n.startswith("testkalkan-run-")]
        after = inspect_state([c["name"] for c in self.containers.values()])
        before = self.extra["env"]["containers"]
        unplanned = {n: {"before": before.get(n, {}).get("restart_count"), "after": v.get("restart_count"),
                         "oom": v.get("oom_killed")} for n, v in after.items()
                     if (v.get("restart_count") or 0) != (before.get(n, {}).get("restart_count") or 0)
                     or v.get("oom_killed")}
        self.extra["containers_after"] = after
        self.phase("REC-read")
        cfg = dict(self.plan["read_load"], repetitions=1)
        self.mint([a["username"] for a in self.accounts[:5]])
        s = self.read_level("REC5", 5, 1, cfg)
        pre = next((r for r in self.read_summary if r["phase"] == "R5" and r["rep"] == "pooled"), None)
        self.rep.step("REC-01", "Toparlanma: yük bittikten sonra Celery kuyruğu boş, aktif analiz yok, sandbox "
                      "container'ı kalmadı, plansız yeniden başlatma/OOM yok, okuma yükü (5 kullanıcı) hatasız",
                      llen == 0 and integ_all["active_runs_global"] == 0 and not leftovers and not unplanned
                      and s["unexpected"] == 0,
                      {"redis_llen": llen, "active_runs": integ_all["active_runs_global"], "sandbox_leftovers": leftovers,
                       "unplanned_restart_or_oom": unplanned,
                       "read_after": {k: s[k] for k in ("throughput_rps", "latency_ms", "unexpected")},
                       "read_before_pooled": {k: pre[k] for k in ("throughput_rps", "latency_ms")} if pre else None})
        self.extra["integrity_all"] = integ_all
        self.rep.step("INT-01", "Bütün deney analizlerinde (kuyruk, eşzamanlılık, sandbox, yeniden başlatma, karma, "
                      "LLM) kayıt bütünlüğü: kayıp kayıt, yinelenen görev kimliği/yürütme satırı, açık satır, eksik "
                      "yürütme ve sahiplik karışması yok",
                      integ_all["missing_runs"] == [] and integ_all["duplicate_task_ids_global"] == 0
                      and integ_all["duplicate_execution_rows"] == 0 and integ_all["open_execution_rows"] == 0
                      and integ_all["completed_with_missing_executions"] == [] and integ_all["wrong_owner"] == []
                      and integ_all["null_task_ids_started"] == [] and integ_all["tests_linked_to_foreign_endpoint"] == 0,
                      integ_all)

    def transitions(self, logs_text: str) -> None:
        ids = set(self.runs_meta)
        seq: dict[int, list] = {}
        for ln in logs_text.splitlines():
            try:
                rec = json.loads(ln)
            except ValueError:
                continue
            rid = rec.get("analysis_run_id")
            if rid not in ids:
                continue
            ev, f = rec.get("event"), rec.get("fields") or {}
            if ev == "analysis.created":
                seq.setdefault(rid, []).append((rec.get("ts") or rec.get("timestamp") or "", None, f.get("status")))
            elif ev == "analysis.status_changed":
                seq.setdefault(rid, []).append((rec.get("ts") or rec.get("timestamp") or "", f.get("from_status"),
                                                f.get("to_status")))
        bad, chain_breaks, final_mismatch, covered = {}, {}, {}, 0
        for rid, items in seq.items():
            items.sort(key=lambda x: x[0])
            trans = [(a, b) for _, a, b in items if a is not None]
            inv = M.invalid_transitions(trans)
            if inv:
                bad[rid] = inv
            states = [b for _, _, b in items]
            for (_, a, _), prev in zip(items[1:], states[:-1]):
                if a is not None and a != prev:
                    chain_breaks.setdefault(rid, []).append((prev, a))
            row = self.run_rows.get(rid)
            if row and states and states[-1] != row["status"]:
                final_mismatch[rid] = {"log": states[-1], "db": row["status"]}
            covered += 1
        self.extra["transitions"] = {"runs_with_logs": covered, "runs_total": len(ids), "invalid": bad,
                                     "chain_breaks": chain_breaks, "final_mismatch": final_mismatch}
        self.rep.step("INT-02", "AnalysisRun durum geçişleri (H8-04 logları): yalnızca izin verilen geçişler, zincir "
                      "kopukluğu yok, son durum veritabanıyla aynı", covered > 0 and not bad and not chain_breaks
                      and not final_mismatch, self.extra["transitions"] | {"coverage": f"{covered}/{len(ids)}"})

    # ------------------------------------------------------------------ çalıştır
    def run(self) -> int:
        self.containers = compose_containers()
        svc_of = {v["name"]: k for k, v in self.containers.items()}
        state = inspect_state([c["name"] for c in self.containers.values()])
        limits = {k: state.get(v["name"], {}).get("mem_limit_bytes") for k, v in self.containers.items()}
        limits["sandbox"] = 768 * 1024 * 1024
        self.abort = threading.Event()
        self.sampler = Sampler(svc_of, limits, self.plan["stop_conditions"])
        events = subprocess.Popen(["docker", "events", "--format", "{{json .}}", "--filter", "type=container"],
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        ev_lines: list[str] = []
        ev_thread = threading.Thread(target=lambda: ev_lines.extend(iter(events.stdout.readline, "")), daemon=True)
        ev_thread.start()
        self.sampler.start()
        try:
            self.guarded("ENV-01", "Ortam", self.env)
            if self.args.profile == "probe":
                # Yalnızca Q-10 kök neden sondası (tam deney tekrarı olmadan); sonuçlar ayrı raporlanır.
                self.guarded("SBX-02", "Sandbox stdin (nonce) teslimi", self.stdin_probe)
                return self.rep.finish()
            self.phase("IDLE-pre")
            time.sleep(15)
            self.guarded("SET-01", "Kurulum", self.setup)
            self.guarded("PIPE-01", "Taban çizgisi", self.baseline_pipeline)
            self.guarded("Q", "Analiz kuyruğu", self.queue_levels)
            self.guarded("CON", "Eşzamanlılık durumları", self.concurrency_cases)
            self.guarded("SBX-01", "Sandbox yük altında", self.sandbox_under_load)
            self.guarded("SBX-02", "Sandbox stdin (nonce) teslimi", self.stdin_probe)
            self.guarded("RST-01", "Worker yeniden başlatma", self.worker_restart)
            logs_q = compose("logs", "--no-color", "--no-log-prefix", "backend", "worker", timeout=300).stdout
            self.guarded("R", "Okuma yükü", lambda: self.read_load("read_load", "R"))
            self.guarded("S", "Stres", lambda: self.read_load("stress", "S"))
            self.guarded("MIX-01", "Karma akış", self.mixed)
            self.guarded("RL-01", "Hız sınırı", self.rate_limit)
            self.guarded("REP-01", "Raporlar", self.reports)
            self.guarded("LLM-01", "Gerçek Ollama", self.llm_real)
            self.guarded("STUB-01", "Stub", self.stub)
            self.guarded("REC-01", "Toparlanma", self.recovery)
            self.phase("IDLE-post")
            time.sleep(15)
            logs_end = compose("logs", "--no-color", "--no-log-prefix", "backend", "worker", timeout=300).stdout
            for name, text in (("loglar-kuyruk.jsonl.gz", logs_q), ("loglar-son.jsonl.gz", logs_end)):
                with gzip.open(self.out / "ham" / name, "wt", encoding="utf-8") as fh:
                    fh.write(text)
            self.guarded("INT-02", "Durum geçişleri", lambda: self.transitions(dedup_lines(logs_q, logs_end)))
        finally:
            self.sampler.halt.set()
            self.sampler.join(timeout=60)
            events.terminate()
            ev_thread.join(timeout=10)
            self.save(ev_lines)
        return self.rep.finish()

    def save(self, ev_lines: list[str]):
        o = self.out
        write_json(o / "plan.json", self.plan)
        with gzip.open(o / "istekler.csv.gz", "wt", encoding="utf-8", newline="") as fh:
            cols = ["phase", "level", "rep", "vu", "endpoint", "method", "t_rel_s", "latency_ms", "status", "error",
                    "outcome", "in_window"]
            w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            w.writerows(self.requests)
        write_json(o / "okuma-ozeti.json", self.read_summary)
        write_csv(o / "kaynaklar.csv", self.sampler.rows)
        write_csv(o / "host.csv", self.sampler.host)
        write_csv(o / "eta-ornekleri.csv", self.eta_samples)
        write_csv(o / "kuyruk-ornekleri.csv", self.queue_samples)
        runs = []
        for rid, row in sorted(self.run_rows.items()):
            meta = self.runs_meta.get(rid, {})
            runs.append({**meta, **row})
        write_json(o / "analizler.json", runs)
        events = []
        for ln in ev_lines:
            try:
                e = json.loads(ln)
            except ValueError:
                continue
            attrs = (e.get("Actor") or {}).get("Attributes") or {}
            name = attrs.get("name", "")
            if not (name.startswith("testkalkan-run-") or name in {c["name"] for c in self.containers.values()}):
                continue
            if e.get("Action") not in ("create", "start", "die", "oom", "kill", "destroy", "restart", "stop"):
                continue
            events.append({"time_ns": e.get("timeNano"), "action": e.get("Action"), "name": name,
                           "exit_code": attrs.get("exitCode")})
        write_json(o / "docker-olaylari.json", events)
        self.extra["stopped_levels"] = self.stopped_levels
        self.extra["sampler_breaches"] = self.sampler.breach
        write_json(o / "ek.json", {k: v for k, v in self.extra.items() if k != "env"})


def write_csv(path: Path, rows: list[dict]) -> None:
    cols: list[str] = []
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def no_endpoint_zip() -> bytes:
    """Kontrollü hata girdisi: destek_api, ``urls.py`` boş ``urlpatterns`` ile değiştirilmiş. Ürün bu durumu AST
    aşamasında ``AST_NO_ENDPOINTS`` ile sınıflandırır (bkz. test_h6_07_ast_integration). İlk turdaki "fixture
    verisi çıkarılmış" girdisi hata üretmedi (koşu COMPLETED oldu): kontrollü hata girdisi değildi."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(vc.FIXTURE.rglob("*")):
            rel = p.relative_to(vc.FIXTURE).as_posix()
            if not p.is_file() or "__pycache__" in p.parts or p.suffix == ".pyc":
                continue
            if rel == "destek_projesi/urls.py":
                z.writestr("destek_api/" + rel, "urlpatterns = []\n")
            else:
                z.write(p, "destek_api/" + rel)
    return buf.getvalue()


def dedup_lines(*texts: str) -> str:
    """Log anlık görüntülerini birleştirir; ``docker compose logs`` her çağrıda baştan verdiği için aynı satır
    birden çok görüntüde bulunur. Birebir aynı satırlar bir kez sayılır (ms zaman damgası + koşu + olay içerir)."""
    return "\n".join(dict.fromkeys(line for text in texts for line in text.splitlines() if line.strip()))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--profile", choices=["full", "smoke", "probe"], default="full")
    args = ap.parse_args()
    return Experiment(args).run()


if __name__ == "__main__":
    sys.exit(main())
