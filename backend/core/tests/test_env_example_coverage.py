"""Final hazırlık denetimi (F-021 tekrarı): ``config/settings.py`` içinde ortam değişkeninden okunan her ayar,
örnek ortam dosyalarından en az birinde (etkin veya yorum satırı olarak) belgelenmiş olmalıdır.

Yeni bir ayar eklenip örnek dosyalar güncellenmediğinde, operatör o ayarın varlığını ancak kaynak kodu okuyarak
öğrenebilir; bu test bu sapmayı CI'da yakalar.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SETTINGS = ROOT / "backend" / "config" / "settings.py"
EXAMPLES = (ROOT / "backend" / ".env.example", ROOT / ".env.docker.example")

_READ = re.compile(r'(?:env_[a-z_]+|os\.environ\.get|os\.getenv)\(\s*"([A-Z][A-Z0-9_]+)"')
_DOCUMENTED = re.compile(r"^#?\s*([A-Z][A-Z0-9_]+)=", re.M)


def _settings_variables() -> set[str]:
    return set(_READ.findall(SETTINGS.read_text("utf-8")))


def _documented_variables() -> set[str]:
    names: set[str] = set()
    for path in EXAMPLES:
        names |= set(_DOCUMENTED.findall(path.read_text("utf-8")))
    return names


def test_settings_reads_environment_through_helpers():
    # Ayrıştırıcının boş sonuçla sessizce geçmesini önler.
    assert len(_settings_variables()) >= 50


def test_every_settings_environment_variable_is_documented_in_an_example_file():
    missing = sorted(_settings_variables() - _documented_variables())
    assert missing == [], f"Örnek ortam dosyalarında belgelenmemiş ayarlar: {missing}"
