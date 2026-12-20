#!/usr/bin/env bash
# Aşama C2: 3 negatif senaryoyu GERÇEK fl_server/fl_client süreçleriyle çalıştırır;
# reddin hem sunucu günlüğünde hem istemcinin kendi çıktısında görünmesini sağlar.
#   1) kayıtsız 5. istemci          -> UNKNOWN_CLIENT
#   2) yanlış özel anahtar          -> BAD_SIGNATURE
#   3) yetkisi kaldırılmış istemci  -> REVOKED
# Çıktılar: results/auth_negative_logs/
set -uo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"
PY="$ROOT_DIR/.venv/bin/python"
export CUDA_VISIBLE_DEVICES=""
LOG_DIR="results/auth_negative_logs"
mkdir -p "$LOG_DIR"
rm -f "$LOG_DIR"/*.log

FL_PORT=8097
AUTH_PORT=8398

start_server() {  # $1 = kayıt dosyası, $2 = log adı
  "$PY" -m src.fl_server --server-address 127.0.0.1:$FL_PORT --num-clients 4 \
    --auth-port $AUTH_PORT --auth-registry "$1" > "$LOG_DIR/$2_server.log" 2>&1 &
  SERVER_PID=$!
  for _ in $(seq 1 80); do ss -ltn | grep -q ":$AUTH_PORT " && break; sleep 0.5; done
}

stop_server() { kill "$SERVER_PID" 2>/dev/null; wait "$SERVER_PID" 2>/dev/null; }

try_client() {  # $1 = client-id, $2 = özel anahtar, $3 = log adı
  "$PY" -m src.fl_client --client-id "$1" --server-address 127.0.0.1:$FL_PORT \
    --private-key "$2" --auth-port $AUTH_PORT > "$LOG_DIR/$3_client.log" 2>&1
  echo "[çıkış kodu: $?]" >> "$LOG_DIR/$3_client.log"
}

echo "== Senaryo 1 ve 2: normal kayıt dosyası =="
start_server configs/authorized_clients.json neg1_neg2
try_client 5 keys/client_1_private.pem neg1_unregistered
try_client 1 keys/client_2_private.pem neg2_wrong_key
stop_server

echo "== Senaryo 3: client_3 yetkisi kaldırılmış kayıt dosyası =="
REVOKED_REGISTRY="$(mktemp --suffix=.json)"
"$PY" - "$REVOKED_REGISTRY" <<'EOF'
import json, sys
reg = json.load(open("configs/authorized_clients.json", encoding="utf-8"))
reg["client_3"]["revoked"] = True
json.dump(reg, open(sys.argv[1], "w", encoding="utf-8"))
EOF
start_server "$REVOKED_REGISTRY" neg3
try_client 3 keys/client_3_private.pem neg3_revoked
stop_server
rm -f "$REVOKED_REGISTRY"

echo
echo "=== İSTEMCİ ÇIKTILARI ==="
grep -H "KİMLİK DOĞRULAMA\|çıkış kodu" "$LOG_DIR"/*_client.log
echo
echo "=== SUNUCU GÜNLÜKLERİ ==="
grep -H "AĞ-RED" "$LOG_DIR"/*_server.log
