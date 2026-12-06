"""Yardımcı (tanı): ürünün AST analizinin uç nokta yollarını ve işlemlerini yazdırır (kapsam eşleyicisini doğrulamak için)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run as R  # noqa: E402

user, _ = R.get_user_model().objects.get_or_create(username="pdq_ast_dump")
client = R.APIClient()
client.force_authenticate(user=user)
for project in sys.argv[1:]:
    ctx = R.product_context(client, project)
    for ep in (ctx["run"].ast_results or {}).get("endpoints", [])[:6]:
        print(project, json.dumps({"path": ep.get("path"), "operations": ep.get("operations")}, ensure_ascii=False)[:300])
