"""PDQ-MUTATION altyapısının birim testleri (Django gerektirmez).

Çalıştırma (depo kökünden): python -m pytest experiments/pdq_mutation/tests -q
"""
import ast
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))

import inventory as inv  # noqa: E402
from operators import mutants_for_source  # noqa: E402

PERM = '''from rest_framework.permissions import SAFE_METHODS, BasePermission


class Erisim(BasePermission):
    """Açıklama: şçğıöü — çok baytlı karakter konumları kaydırmamalı."""

    def has_object_permission(self, request, view, obj):
        sahip = obj.sahip_id == request.user.id or request.user.is_staff  # yorum: ğüş
        if request.method in SAFE_METHODS:
            return sahip
        return True
'''

VIEWS = '''from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView


class Liste(APIView):
    permission_classes = [IsAuthenticated]  # açıklama: çok baytlı

    def get(self, request):
        return Not.objects.filter(sahip=request.user)
'''


def by_op(text, rel="x/permissions.py"):
    out = {}
    for m, mutated in mutants_for_source("p", rel, text):
        out.setdefault(m.operator, []).append((m, mutated))
    return out


def test_only_target_span_changes_and_multibyte_lines_survive():
    for m, mutated in mutants_for_source("p", "x/permissions.py", PERM):
        ast.parse(mutated)
        assert mutated.replace(m.replacement, m.original, 1) == PERM, m
        assert "şçğıöü" in mutated and "ğüş" in mutated


def test_expected_operators_are_generated():
    ops = by_op(PERM)
    assert {"OBJ_PERM_TRUE", "CMP_NEGATE", "BOOLOP_SWAP", "STAFF_TRUE"} <= set(ops)
    # zaten ``return True`` olan dönüş mutasyona uğramaz
    assert [m.original for m, _ in ops["OBJ_PERM_TRUE"]] == ["return sahip"]


def test_weakened_permission_gets_missing_import():
    ops = by_op(VIEWS, "x/views.py")
    (m, mutated), = ops["PERM_WEAKEN"]
    assert m.replacement == "AllowAny"
    assert mutated.startswith("from rest_framework.permissions import AllowAny\n")
    assert "permission_classes = [AllowAny]" in mutated
    (drop, dropped), = ops["PERM_DROP"]
    assert "permission_classes = []" in dropped
    (q, unscoped), = ops["QUERYSET_UNSCOPE"]
    assert "Not.objects.all()" in unscoped


def test_mutant_ids_are_stable_and_unique():
    first = [m.mutant_id for m, _ in mutants_for_source("p", "x/permissions.py", PERM)]
    second = [m.mutant_id for m, _ in mutants_for_source("p", "x/permissions.py", PERM)]
    assert first == second and len(set(first)) == len(first)


def test_frozen_inventory_matches_regeneration():
    import json
    body = json.loads((HERE / "mutants.json").read_text(encoding="utf-8"))
    assert inv.sha(json.dumps(body["mutants"], ensure_ascii=False, sort_keys=True)) == body["inventory_sha256"]
    rebuilt = inv.build()
    assert rebuilt["inventory_sha256"] == body["inventory_sha256"]
    for entry in body["mutants"]:
        assert inv.sha(inv.regenerate(entry)) == entry["mutated_file_sha256"]


def test_regenerate_refuses_changed_original(tmp_path, monkeypatch):
    entry = {"id": "x", "project": "p", "file": "a.py", "original_file_sha256": "0" * 64,
             "mutated_file_sha256": "0" * 64}
    (tmp_path / "a.py").write_text(PERM, encoding="utf-8")
    monkeypatch.setitem(inv.PROJECTS, "p", tmp_path)
    with pytest.raises(RuntimeError, match="değişmiş"):
        inv.regenerate(entry)
