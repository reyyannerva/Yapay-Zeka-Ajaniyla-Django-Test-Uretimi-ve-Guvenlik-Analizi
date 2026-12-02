"""`agent` paketini (depo kökü) import yoluna ekler — H6-01 / Issue #45.

Backend ``backend/core`` altındadır; H3/H5 generatörleri ve #48 doğrulama modülü depo kökündeki
``agent/`` altındadır. Bu modül, depo kökünü ``sys.path``'e ekleyerek ``import agent...`` çalışmasını
sağlar. Yan etki içe aktarımda bir kez uygulanır.
"""
from __future__ import annotations

import sys
from pathlib import Path

# .../backend/core/generation/_agentpath.py -> parents[3] = depo kökü
REPO_ROOT = Path(__file__).resolve().parents[3]

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
