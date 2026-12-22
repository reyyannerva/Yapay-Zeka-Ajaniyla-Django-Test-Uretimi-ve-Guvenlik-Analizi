#!/usr/bin/env bash
# H8-05 / #62 — imaj ve bağımlılık güvenlik taraması + Git geçmişinde sır taraması.
#
#   bash e2e/h8-05/scan.sh <çıktı-dizini> [imaj etiketi (TK_IMAGE_TAG, varsayılan h8-01)]
#
# * Trivy (sabit sürüm + digest): TestKalkan imajları (backend, worker, frontend, sandbox) ve Compose'daki üçüncü
#   taraf imajlar; işletim sistemi paketleri + Python/Node bağımlılıkları. Önem: HIGH, CRITICAL. Sır tarayıcısı da açık.
# * npm audit: frontend production bağımlılıkları (geliştirme bağımlılıkları imaja girmez).
# * gitleaks (sabit sürüm + digest): GitHub'daki deponun tam aynası (bütün dallar ve geçmiş).
#
# Çıktılar: <dizin>/trivy-<ad>.json, npm-audit.json, gitleaks.json ve özet tarama-ozeti.json. Taramalar internet
# gerektirir (zafiyet veritabanı, depo aynası). Betik bulguları değerlendirmez; değerlendirme belgededir.
set -euo pipefail
out="${1:?çıktı dizini gerekli}"
tag="${2:-${TK_IMAGE_TAG:-h8-01}}"
root="$(cd "$(dirname "$0")/../.." && pwd)"
mkdir -p "$out"
out="$(cd "$out" && pwd -W 2>/dev/null || pwd)"

TRIVY="aquasec/trivy:0.67.2@sha256:e2b22eac59c02003d8749f5b8d9bd073b62e30fefaef5b7c8371204e0a4b0c08"
GITLEAKS="zricethezav/gitleaks:v8.28.0@sha256:cdbb7c955abce02001a9f6c9f602fb195b7fadc1e812065883f695d1eeaba854"
REPO_URL="${REPO_URL:-https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi.git}"

images=(
  "backend=testkalkan-backend:$tag"
  "worker=testkalkan-worker:$tag"
  "frontend=testkalkan-frontend:$tag"
  "sandbox=testkalkan-sandbox:h7-02"
)
# Compose'daki üçüncü taraf imajlar (sürümleri docker-compose.yml'den okunur).
while read -r img; do
  name="$(basename "${img%%[:@]*}")"
  images+=("$name=$img")
done < <(grep -E '^\s+image:\s+[a-z].*[:@]' "$root/docker-compose.yml" | grep -v testkalkan | awk '{print $2}' | sort -u)

cache="trivy-cache-h805"
docker volume create "$cache" >/dev/null
for pair in "${images[@]}"; do
  name="${pair%%=*}"; img="${pair#*=}"
  echo "trivy: $img"
  MSYS_NO_PATHCONV=1 docker run --rm -v /var/run/docker.sock:/var/run/docker.sock:ro -v "$cache:/root/.cache" \
    -v "$out:/out" "$TRIVY" image --quiet --scanners vuln,secret --severity HIGH,CRITICAL \
    --format json --output "/out/trivy-$name.json" "$img"
done

echo "npm audit (production bağımlılıkları)"
(cd "$root/frontend" && npm audit --omit=dev --json > "$out/npm-audit.json" 2>/dev/null) || true

echo "gitleaks: depo aynası"
mirror="$(mktemp -d)"
git clone --quiet --mirror "$REPO_URL" "$mirror/repo.git"
mirror_w="$(cd "$mirror" && pwd -W 2>/dev/null || pwd)"
MSYS_NO_PATHCONV=1 docker run --rm -v "$mirror_w/repo.git:/repo:ro" -v "$out:/out" "$GITLEAKS" \
  git /repo --log-opts="--all" --redact --no-banner --report-format json --report-path /out/gitleaks.json \
  --exit-code 0 >/dev/null 2>&1
commits="$(git --git-dir "$mirror/repo.git" rev-list --all | wc -l | tr -d ' ')"
env_in_history="$(git --git-dir "$mirror/repo.git" log --all --name-only --format= | { grep -E '(^|/)\.env$' || true; } | sort -u | tr '\n' ' ')"
rm -rf "$mirror"

python - "$out" "$commits" "$env_in_history" <<'PY'
import json, sys
from collections import Counter
from pathlib import Path
out, commits, env_hist = Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3].split()
summary = {"images": {}}
for f in sorted(out.glob("trivy-*.json")):
    data = json.loads(f.read_text(encoding="utf-8"))
    sev, by_type, fixable, secrets, critical = Counter(), Counter(), Counter(), 0, []
    for r in data.get("Results") or []:
        for v in r.get("Vulnerabilities") or []:
            sev[v["Severity"]] += 1
            by_type[r.get("Type") or r.get("Class")] += 1
            if v.get("FixedVersion"):
                fixable[v["Severity"]] += 1
            if v["Severity"] == "CRITICAL":
                critical.append(f'{v["VulnerabilityID"]} {v["PkgName"]} {v.get("InstalledVersion")}'
                                f' -> {v.get("FixedVersion") or "düzeltme yok"}')
        secrets += len(r.get("Secrets") or [])
    summary["images"][f.stem[6:]] = {"image": data.get("ArtifactName"), "os": (data.get("Metadata") or {}).get("OS"),
                                     "high_critical": dict(sev), "fixable": dict(fixable),
                                     "by_package_type": dict(by_type), "critical": sorted(set(critical)),
                                     "secrets": secrets}
npm = json.loads((out / "npm-audit.json").read_text(encoding="utf-8") or "{}")
summary["npm_audit_production"] = (npm.get("metadata") or {}).get("vulnerabilities")
leaks = json.loads((out / "gitleaks.json").read_text(encoding="utf-8") or "[]")
def leak_class(l: dict) -> str:
    """Maskeli eşleşmeden sınıf: deney verisindeki özet alanı, testlerdeki bilinçli sahte değer ya da incelenmeli."""
    f, m = l["File"], l["Match"]
    if "key_sha256" in m and f.startswith("experiments/"):
        return "deney_ozet_alani_key_sha256"
    if "/tests/" in f or f.endswith((".test.ts", ".test.tsx")) or "CANARY" in m.upper():
        return "test_sahte_veya_kanarya_degeri"
    return "incelenmeli"


summary["gitleaks"] = {"commits_scanned": commits, "findings": len(leaks),
                       "rules": dict(Counter(l["RuleID"] for l in leaks)),
                       "by_class": dict(Counter(leak_class(l) for l in leaks)),
                       "to_review": sorted({f'{l["File"]}:{l["StartLine"]}' for l in leaks
                                            if leak_class(l) == "incelenmeli"})}
summary["dotenv_files_in_history"] = env_hist
(out / "tarama-ozeti.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(json.dumps(summary, ensure_ascii=False, indent=1))
PY
