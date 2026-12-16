"""mutation_ops_v1 işleç testleri (Django gerektirmez)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import operators as O  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
FIXTURES = {
    "destek_api": ROOT / "experiments/h7_03_surprise_inputs/fixtures/destek_api",
    "ekipman_api": ROOT / "experiments/h7_03_surprise_inputs/fixtures/ekipman_api",
    "rota_api": ROOT / "experiments/audit_llm_diag/fixtures/rota_api",
    "siparis_api": ROOT / "experiments/phase2_dev_corpus/fixtures/siparis_api",
    "kurs_api": ROOT / "experiments/phase2_dev_corpus/fixtures/kurs_api",
}

VIEW = '''\
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework import status


class V:
    permission_classes = [IsAuthenticated, IsAdminUser]

    def get_queryset(self):
        return M.objects.filter(sahip=self.request.user)

    def post(self, request):
        if not request.data or len(request.data) > 3:
            return Response(status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_201_CREATED)
'''

PERM = '''\
class P:
    def has_object_permission(self, request, view, obj):
        return obj.sahip_id == request.user.id or request.user.is_staff

    def validate_adet(self, value):
        if value < 1:
            raise ValueError
        return value
'''


def _mutants(tmp_path: Path, code: str, name: str = "views.py"):
    app = tmp_path / "app"
    app.mkdir()
    (app / name).write_text(code, encoding="utf-8")
    return O.generate(tmp_path, "t")


def _by_op(mutants, op):
    return [m for m in mutants if m.operator == op]


def test_view_operators(tmp_path):
    ms, dups = _mutants(tmp_path, VIEW)
    assert "permission_classes = [AllowAny]" in _by_op(ms, "PERM_ALLOWANY")[0].source
    drops = _by_op(ms, "PERM_DROP")
    assert len(drops) == 2 and "permission_classes = [IsAdminUser]" in drops[0].source
    assert "[IsAuthenticated, IsAuthenticated]" in _by_op(ms, "ADMIN_TO_AUTH")[0].source
    assert "M.objects.all()" in _by_op(ms, "QS_ALL")[0].source
    assert len(_by_op(ms, "STATUS_TO_200")) == 2
    assert "if request.data or" in _by_op(ms, "NOT_REMOVE")[0].source
    assert any("len(request.data) >= 3" in m.source for m in _by_op(ms, "CMP_BOUNDARY"))
    assert any("len(request.data) > 4" in m.source for m in _by_op(ms, "CONST_SHIFT"))


def test_permission_and_validator_operators(tmp_path):
    ms, _ = _mutants(tmp_path, PERM, "permissions.py")
    assert "return True" in _by_op(ms, "RETURN_TRUE")[0].source
    assert "return False" in _by_op(ms, "RETURN_FALSE")[0].source
    assert " and request.user.is_staff" in _by_op(ms, "BOOLOP_SWAP")[0].source
    assert "obj.sahip_id != request.user.id" in _by_op(ms, "CMP_NEGATE")[0].source
    noop = _by_op(ms, "VALIDATOR_NOOP")[0].source
    assert "raise" not in noop and "return value" in noop


def test_every_mutant_differs_from_original_and_compiles(tmp_path):
    ms, _ = _mutants(tmp_path, VIEW)
    import ast
    original = ast.unparse(ast.parse(VIEW))
    for m in ms:
        compile(m.source, m.file, "exec")
        assert ast.unparse(ast.parse(m.source)) != original, m.mutant_id


def test_identical_mutants_are_deduplicated(tmp_path):
    ms, dups = _mutants(tmp_path, "class V:\n    permission_classes = [IsAuthenticated]\n")
    assert [m.operator for m in ms] == ["PERM_ALLOWANY"]
    assert dups and dups[0]["operator"] == "AUTH_TO_ANY" and dups[0]["duplicate_of"] == ms[0].mutant_id


def test_non_target_files_and_migrations_are_ignored(tmp_path):
    (tmp_path / "app" / "migrations").mkdir(parents=True)
    (tmp_path / "app" / "migrations" / "views.py").write_text("x = 1 == 1\n", encoding="utf-8")
    (tmp_path / "app" / "models.py").write_text("x = 1 == 1\n", encoding="utf-8")
    assert O.generate(tmp_path, "t") == ([], [])


@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_fixture_mutants_are_deterministic(name):
    first, _ = O.generate(FIXTURES[name], name)
    second, _ = O.generate(FIXTURES[name], name)
    assert first and [m.mutant_id for m in first] == [m.mutant_id for m in second]
    assert len({m.mutant_id for m in first}) == len(first)
