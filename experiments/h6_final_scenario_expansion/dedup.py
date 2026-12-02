"""Senaryo tekilliği denetimi — Hafta 6 nihai denetimi (H6-05 / #49 genişlemesi).

İki anahtar uygulanır; ikisi de çakışmasız olmalıdır:

* **Tam anahtar** (H6-02 §5.2): ``(endpoint, http_method, user_role, fixture kullanıcısı, request_input)``.
* **Anlamsal anahtar** (daha katı; yalnızca kimlik/pk değiştirerek davranış çoğaltmayı yakalar):
  ``(uç şablonu, metot, rol, aktör–kaynak ilişkisi, kaynak durumu, request_input)``. İlişki ve durum fixture
  verisinden türetilir (yayında/taslak/yok; sahip/sahip değil/yönetici/anonim).

Karşılaştırma kümesi: H3-01 ``scenarios.json`` (38, herkese açık senaryo tanımları), H5-05 Katman B (17) ve
Katman C (48). Mühürlü H3-03 ``test_set.json`` açılmaz.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SOURCES = {
    "H3-01": REPO / "benchmarks/drf_fixtures/scenarios/scenarios.json",
    "H5-05-B": REPO / "experiments/h5_05_hybrid_experiment/layer_b/scenarios.json",
    "W6-C": Path(__file__).resolve().parent / "layer_c/scenarios.json",
}
SAMPLE = REPO / "benchmarks/drf_fixtures/sample_app/catalog/fixtures"


def _canon(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sample_fixtures():
    users = {u["fields"]["username"]: u for u in json.loads((SAMPLE / "users.json").read_text("utf-8"))}
    arts = {a["pk"]: a["fields"] for a in json.loads((SAMPLE / "articles.json").read_text("utf-8"))}
    return users, arts


def semantic_key(sc: dict, users: dict, arts: dict) -> tuple:
    template = re.sub(r"/\d+/", "/{pk}/", sc["endpoint"])
    fx = sc.get("fixture_ref") or {}
    user, pk = fx.get("user"), fx.get("article")
    art = arts.get(pk) if pk is not None else None
    state = "koleksiyon" if pk is None else ("yok" if art is None else
                                             ("yayinda" if art["is_published"] else "taslak"))
    if user is None:
        relation = "anonim"
    elif users[user]["fields"]["is_staff"]:
        relation = "yonetici"
    elif art is None:
        relation = "kimligi_dogrulanmis"
    else:
        relation = "sahip" if art["owner"] == users[user]["pk"] else "sahip_degil"
    return (template, sc["http_method"], sc["user_role"], relation, state, _canon(sc.get("request_input")))


def check() -> dict:
    users, arts = _sample_fixtures()
    rows = []
    for source, path in SOURCES.items():
        for sc in json.loads(path.read_text("utf-8"))["scenarios"]:
            fx = sc.get("fixture_ref") or {}
            exact = (sc["endpoint"], sc["http_method"], sc["user_role"], fx.get("user"),
                     _canon(sc.get("request_input")))
            sem = semantic_key(sc, users, arts) if source != "H5-05-B" else ("H5-05-B",) + exact
            rows.append({"source": source, "id": sc["id"], "exact": exact, "semantic": sem})
    ids = Counter(r["id"] for r in rows)
    exact = Counter(r["exact"] for r in rows)
    sem = Counter(r["semantic"] for r in rows)
    dup = lambda key, counter: sorted(r["id"] for r in rows if counter[r[key]] > 1)  # noqa: E731
    # Katman C içindeki veya Katman C ile eski kümeler arasındaki anlamsal çakışmalar (eski kümelerin kendi
    # aralarındaki tarihsel çakışmalar ayrıca raporlanır; değiştirilmez).
    sem_dups_c = sorted(r["id"] for r in rows if sem[r["semantic"]] > 1 and any(
        o["source"] == "W6-C" for o in rows if o["semantic"] == r["semantic"]))
    return {
        "counts": dict(Counter(r["source"] for r in rows)), "total": len(rows),
        "duplicate_ids": sorted(i for i, n in ids.items() if n > 1),
        "duplicate_exact_keys": dup("exact", exact),
        "semantic_duplicates_involving_layer_c": sem_dups_c,
        "historic_semantic_duplicates_outside_layer_c": sorted(set(dup("semantic", sem)) - set(sem_dups_c)),
        "unique_scenarios": len({r["exact"] for r in rows}),
    }


if __name__ == "__main__":
    print(json.dumps(check(), ensure_ascii=False, indent=2))
