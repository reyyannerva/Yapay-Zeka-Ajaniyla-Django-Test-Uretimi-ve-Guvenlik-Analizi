"""Açık nihai kümede (protokol §8: geliştirme verisi) planlama sonucu: ürün koduna göre senaryo durumu. Teknik regresyon."""
import json, os, sys
from pathlib import Path
sys.path[:0] = [os.getcwd(), os.path.dirname(os.getcwd())]
from django.conf import settings; settings.configure(); import django; django.setup()
from core.ast_analysis.report import analyze_source
from core.ast_analysis.source import read_directory
from core.ast_analysis.summary import to_endpoint_summary
from agent.test_generation.rule_based.loaders import parse_endpoint_summary
from agent.test_generation.rule_based.planner import plan_case
from core.generation.project_reference import access_rules, build_cases
from core.generation.engines import access_denial_expected
K = Path(sys.argv[1]); out = {}
for app in ("uygulama_1", "uygulama_2", "uygulama_3"):
    tree = read_directory(K / app, "proje"); rep = analyze_source(tree)
    summ, _ = to_endpoint_summary(rep, tree.fixtures, "proje"); parsed = parse_endpoint_summary(summ)
    users = json.loads(tree.fixtures[parsed.users_fixture]); res = json.loads(tree.fixtures[parsed.resources_fixture]) if parsed.resources_fixture else []
    refs = json.loads((K / app / "reference.json").read_text(encoding="utf-8"))
    rb, llm, _, r = build_cases(access_rules(refs), summ, parsed, users, res)
    if "coverage" in r:
        out[f"_kapsam|{app}"] = r["coverage"]
    rbm = {c.scenario_id: c for c in rb}; llmm = {c.scenario_id: c for c in llm}
    for e in r["entries"]:
        sid = e["scenario_id"]; row = {"durum": e["status"], "kod": e.get("code"), "kullanici": e.get("user"),
                                       "iliski": e.get("actor_relation")}
        if sid in rbm:
            o = plan_case(rbm[sid], parsed, users, res); row["kural_tabanli"] = o.status.value
        if sid in llmm:
            c = llmm[sid]
            row["llm_guvenlik_testi"] = access_denial_expected(c.expected_secure_status, c.user_role,
                resource_exists=getattr(c, "resource_exists", None), has_lookup=c.pk is not None if not hasattr(c, "resource_exists") else bool(c.route_kwargs()), method=c.http_method)
        out[f"{app}|{sid}"] = row
print(json.dumps(out, ensure_ascii=False, sort_keys=True))
