"""H8-03 / #60: varsayılan model adlarının dağıtım yapılandırmaları arasında tutarlılığı.

Dağıtım doğrulamasında (2026-12-22) eski varsayılan ``gemini-1.5-flash`` sağlayıcının model listesinde yoktu;
``gemini-2.5-flash`` ve ``-lite`` ise "yeni kullanıcılara artık sunulmuyor" (404) döndü. Gemini seçilen her analiz
``LLM_MODEL_NOT_FOUND`` ile düşerdi. Varsayılan, gerçek çağrıyla doğrulanan ve tekrarlanabilirlik protokolünün
sabitlediği ``temperature=0`` değerini kabul eden ``gemini-3.1-flash-lite`` modelidir (daha yeni 3.5+ modeller
kullanılan LiteLLM sürümünde ``temperature`` parametresini reddediyor; bkz. docs/deployment/h8-03/).

Bu testler settings varsayılanının, Compose varsayılanının ve örnek ortam dosyalarının aynı modeli
gösterdiğini denetler; biri güncellenip diğeri unutulursa kurulum sessizce farklı modelle çalışmaz.
"""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SETTINGS = ROOT / "backend/config/settings.py"
COMPOSE = ROOT / "docker-compose.yml"
ENV_DOCKER = ROOT / ".env.docker.example"
ENV_BACKEND = ROOT / "backend/.env.example"

EXPECTED = {"GROQ_MODEL": "openai/gpt-oss-120b", "GEMINI_MODEL": "gemini-3.1-flash-lite"}
RETIRED_GEMINI = ("gemini-1.5-flash", "gemini-2.5-flash")


def _settings_default(var: str) -> str:
    m = re.search(rf'env_str\("{var}",\s*"([^"]+)"\)', SETTINGS.read_text(encoding="utf-8"))
    assert m, f"{var} settings varsayılanı bulunamadı"
    return m.group(1)


def _compose_default(var: str) -> str:
    m = re.search(rf"^\s*{var}:\s*\$\{{{var}:-([^}}]+)\}}", COMPOSE.read_text(encoding="utf-8"), re.M)
    assert m, f"{var} Compose varsayılanı bulunamadı"
    return m.group(1)


def _env_example(path: Path, var: str) -> str:
    m = re.search(rf"^{var}=(.*)$", path.read_text(encoding="utf-8"), re.M)
    assert m, f"{var} {path.name} içinde yok"
    return m.group(1).strip()


@pytest.mark.parametrize("var", sorted(EXPECTED))
def test_model_default_is_consistent_across_deploy_configs(var):
    observed = {
        "settings.py": _settings_default(var),
        "docker-compose.yml": _compose_default(var),
        ".env.docker.example": _env_example(ENV_DOCKER, var),
        "backend/.env.example": _env_example(ENV_BACKEND, var),
    }
    assert set(observed.values()) == {EXPECTED[var]}, observed


def test_ollama_compose_default_matches_docker_env_example():
    assert _compose_default("OLLAMA_MODEL") == _env_example(ENV_DOCKER, "OLLAMA_MODEL")


def test_retired_gemini_models_are_not_configured_defaults():
    texts = {p.name: p.read_text(encoding="utf-8") for p in (SETTINGS, COMPOSE, ENV_DOCKER, ENV_BACKEND)}
    for name, text in texts.items():
        for model in RETIRED_GEMINI:
            assert not re.search(rf"(=|:-|\"){re.escape(model)}(\"|\}}|\s*$)", text, re.M), (name, model)
