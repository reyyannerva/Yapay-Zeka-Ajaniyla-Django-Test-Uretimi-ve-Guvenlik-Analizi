#!/usr/bin/env bash
# H8-06 / #63 — README'deki Docker kurulum adımlarının temiz bir klonda birebir uygulanması ve süre/sonuç kaydı.
#
# Kullanım (herhangi bir dizinden):
#   bash e2e/h8-06/clean_install.sh <klon_dizini> <git_ref> <çıktı_dizini>
# Ortam (isteğe bağlı):
#   CLEAN_REPO_URL    klonlanacak depo (varsayılan: GitHub'daki proje deposu)
#   CLEAN_PROJECT     Compose proje adı (varsayılan tkclean)  ┐ Aynı makinede başka TestKalkan yığınları varken
#   CLEAN_PORT_BASE   port tabanı (varsayılan 28000 → 28000/28080/28025) │ çakışmamak için (README "Aynı makinede
#   CLEAN_IMAGE_TAG   imaj etiketi (varsayılan h806-clean)    ┘ ikinci kurulum"). Tek kurulumda gerekmez.
#   CLEAN_KEYS_FROM   Groq/Gemini anahtarlarının kopyalanacağı .env (isteğe bağlı; değerler yazdırılmaz)
#   CLEAN_NO_CACHE    1 ise imajlar önbelleksiz ve taban imajları çekilerek derlenir (varsayılan 1)
#
# Klon dizini boş olmalıdır. Betik başka hiçbir Compose projesine, volume'a veya imaj etiketine dokunmaz.
# Çıktılar: <çıktı_dizini>/clean-install.json ve adım logları (gizli değer içermez).
set -euo pipefail
DIR="${1:?klon dizini}"; REF="${2:?git ref}"; OUT="${3:?çıktı dizini}"
URL="${CLEAN_REPO_URL:-https://github.com/reyyannerva/Yapay-Zeka-Ajaniyla-Django-Test-Uretimi-ve-Guvenlik-Analizi.git}"
PROJECT="${CLEAN_PROJECT:-tkclean}"; BASE="${CLEAN_PORT_BASE:-28000}"; TAG="${CLEAN_IMAGE_TAG:-h806-clean}"
PY="${PYTHON:-python}"
mkdir -p "$OUT"; OUT="$(cd "$OUT" && pwd)"
[ ! -e "$DIR" ] || [ -z "$(ls -A "$DIR")" ] || { echo "klon dizini boş değil: $DIR" >&2; exit 2; }
STEPS="$OUT/steps.tsv"; : > "$STEPS"

step() {  # step <ad> <log> <komut...>: süre ve çıkış kodu kaydedilir; hata akışı durdurur
  local name="$1" log="$2"; shift 2
  local t0=$(date +%s) rc=0
  echo "=== $name"
  "$@" > "$OUT/$log" 2>&1 || rc=$?
  printf '%s\t%s\t%s\t%s\n' "$name" "$rc" "$(( $(date +%s) - t0 ))" "$log" >> "$STEPS"
  tail -3 "$OUT/$log"
  [ "$rc" = 0 ] || { echo "ADIM BAŞARISIZ: $name (çıkış $rc)" >&2; exit "$rc"; }
}
# Git Bash (Windows) "/srv/..." gibi argümanları "C:/Program Files/Git/srv/..." yapar; Linux/macOS'ta etkisizdir.
setenv() { MSYS_NO_PATHCONV=1 MSYS2_ARG_CONV_EXCL='*' "$PY" - "$1" "$2" <<'PY'
import sys, re, pathlib
key, value = sys.argv[1], sys.argv[2]
p = pathlib.Path(".env"); s = p.read_text(encoding="utf-8")
line = f"{key}={value}"
s, n = re.subn(rf"^{re.escape(key)}=.*$", lambda m: line, s, flags=re.M)
if not n: s = s.rstrip("\n") + "\n" + line + "\n"
p.write_text(s, encoding="utf-8", newline="\n")
PY
}

# 1) README "Kurulum" adım 1: klon
step clone clone.log git clone --depth 1 --branch "$REF" "$URL" "$DIR"
cd "$DIR"
COMMIT="$(git rev-parse HEAD)"

# 2) Adım 2: ortam dosyası ve üç zorunlu gizli değer (openssl rand -hex 32)
cp .env.docker.example .env
for k in DJANGO_SECRET_KEY POSTGRES_PASSWORD REDIS_PASSWORD; do setenv "$k" "$(openssl rand -hex 32)"; done
# Aynı makinedeki diğer yığınlarla çakışmamak için (README sorun giderme: "Aynı makinede ikinci kurulum")
setenv COMPOSE_PROJECT_NAME "$PROJECT"; setenv TK_IMAGE_TAG "$TAG"; setenv SANDBOX_IMAGE "testkalkan-sandbox:$TAG"
setenv SANDBOX_WORK_ROOT "/srv/testkalkan/work-$PROJECT"
setenv BACKEND_PORT "$BASE"; setenv FRONTEND_PORT "$((BASE + 80))"; setenv MAILPIT_UI_PORT "$((BASE + 25))"
setenv FRONTEND_PASSWORD_RESET_URL "http://localhost:$((BASE + 80))/reset-password"
# README "SMTP": yerel deneme için Mailpit
setenv EMAIL_BACKEND django.core.mail.backends.smtp.EmailBackend
if [ "$(uname -s)" = Linux ]; then setenv DOCKER_SOCKET_GID "$(stat -c %g /var/run/docker.sock)"; fi
if [ -n "${CLEAN_KEYS_FROM:-}" ]; then
  for k in GROQ_API_KEY GEMINI_API_KEY; do
    v="$(grep -E "^$k=" "$CLEAN_KEYS_FROM" | head -1 | cut -d= -f2- || true)"
    [ -n "$v" ] && setenv "$k" "$v"
  done
fi
unset v

# 3) Adım 3: imajlar ve yığın
if [ "${CLEAN_NO_CACHE:-1}" = 1 ]; then
  step build build.log docker compose build --pull --no-cache
else
  step build build.log docker compose build
fi
step up up.log docker compose --profile mail up -d --wait --wait-timeout 600
# 4) Adım 4: yerel model
step ollama_init ollama-init.log docker compose run --rm ollama-init
# 5) Adım 5: kullanıcı hesabı (README'de etkileşimli; burada aynı komut --noinput ile)
ADMIN_USER="h806_admin_$(openssl rand -hex 3)"; ADMIN_PASS="$(openssl rand -hex 16)"
step createsuperuser createsuperuser.log docker compose exec -T -e DJANGO_SUPERUSER_USERNAME="$ADMIN_USER" \
  -e DJANGO_SUPERUSER_PASSWORD="$ADMIN_PASS" -e DJANGO_SUPERUSER_EMAIL="$ADMIN_USER@example.test" \
  backend python manage.py createsuperuser --noinput

# Kurulum sonrası gözlemler (README "Servis adresleri" ve "Günlük işletim")
FRONT="http://127.0.0.1:$((BASE + 80))"; BACK="http://127.0.0.1:$BASE"; MAIL="http://127.0.0.1:$((BASE + 25))"
docker compose ps -a --format 'table {{.Service}}\t{{.Image}}\t{{.State}}\t{{.Status}}\t{{.Ports}}' > "$OUT/services.txt"
docker compose logs --no-color --no-log-prefix migrate > "$OUT/migrate.log" 2>&1
docker image ls --format '{{.Repository}}:{{.Tag}}  {{.Size}}' | grep -E ":$TAG\b" > "$OUT/images.txt" || true
docker volume ls --format '{{.Name}}' | grep -E "^${PROJECT}_" > "$OUT/volumes.txt" || true
ADMIN_USER="$ADMIN_USER" ADMIN_PASS="$ADMIN_PASS" "$PY" - "$OUT" "$FRONT" "$BACK" "$MAIL" "$COMMIT" "$REF" "$URL" <<'PY'
import json, os, sys, urllib.request, urllib.error
from datetime import datetime, timezone
out, front, back, mail, commit, ref, url = sys.argv[1:]
def get(u, data=None, headers=None):
    req = urllib.request.Request(u, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")
    except OSError as e:
        return None, type(e).__name__
checks = {}
st, body = get(back + "/api/health/ready/"); checks["backend_ready"] = {"status": st, "body": body[:200]}
st, body = get(front + "/"); checks["frontend_index"] = {"status": st, "has_root": '<div id="root">' in body}
st, body = get(front + "/api/health/live/"); checks["frontend_api_proxy"] = {"status": st}
st, body = get(mail + "/api/v1/info"); checks["mailpit"] = {"status": st}
creds = json.dumps({"username": os.environ["ADMIN_USER"], "password": os.environ["ADMIN_PASS"]}).encode()
st, body = get(front + "/api/auth/login/", creds, {"Content-Type": "application/json"})
checks["superuser_login_via_frontend"] = {"status": st, "access_token_issued": '"access"' in body}
steps = []
for line in open(os.path.join(out, "steps.tsv"), encoding="utf-8"):
    name, rc, secs, log = line.rstrip("\n").split("\t")
    steps.append({"step": name, "exit": int(rc), "seconds": int(secs), "log": log})
services = open(os.path.join(out, "services.txt"), encoding="utf-8").read().splitlines()
ok = all(s["exit"] == 0 for s in steps) and checks["backend_ready"]["status"] == 200 \
    and checks["frontend_index"]["status"] == 200 and checks["frontend_api_proxy"]["status"] == 200 \
    and checks["superuser_login_via_frontend"]["access_token_issued"]
report = {"report": "H8-06 temiz kurulum", "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
          "repo": url, "ref": ref, "commit": commit, "steps": steps,
          "total_seconds": sum(s["seconds"] for s in steps), "checks": checks, "services": services, "ok": ok}
json.dump(report, open(os.path.join(out, "clean-install.json"), "w", encoding="utf-8", newline="\n"),
          ensure_ascii=False, indent=2)
print(json.dumps({"ok": ok, "total_seconds": report["total_seconds"], "commit": commit}, ensure_ascii=False))
sys.exit(0 if ok else 1)
PY
unset ADMIN_PASS
