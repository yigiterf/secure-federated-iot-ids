#!/usr/bin/env bash
# Aşama C: "Yanlış/güvenilmeyen sunucu sertifikasıyla bağlantının reddedildiğini
# gösteriniz" maddesinin testi.
#
# Mantık: Gerçek sunucumuz certs/ca.pem tarafından imzalı certs/server.pem'i kullanıyor.
# Burada BAŞKA (alakasız, "rogue") bir CA üretip istemciye KASITLI olarak YANLIŞ CA'yı
# veriyoruz. İstemci "bu sunucunun sertifikası benim bildiğim CA'dan değil" diyip
# bağlantıyı TLS el sıkışması (handshake) aşamasında reddetmeli.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"
PY="$ROOT_DIR/.venv/bin/python"
LOG_DIR="$ROOT_DIR/results/fl_local_test_logs"
mkdir -p "$LOG_DIR"

ROGUE_DIR="$(mktemp -d)"
trap 'rm -rf "$ROGUE_DIR"' EXIT

echo "[1/3] Alakasız bir 'rogue' CA üretiliyor (gerçek sunucuyla hiç ilgisi yok)..."
openssl req -x509 -new -nodes -newkey ed25519 -days 1 \
  -subj "/CN=Rogue-CA-Not-The-Real-One" \
  -out "$ROGUE_DIR/rogue_ca.pem" -keyout "$ROGUE_DIR/rogue_ca.key" 2>/dev/null

ADDRESS="127.0.0.1:8443"

echo "[2/3] Gerçek sunucu TLS ile başlatılıyor (gerçek ca.pem/server.pem ile)..."
"$PY" -m src.fl_server --server-address "$ADDRESS" --num-rounds 1 --num-clients 1 \
  --ca-cert certs/ca.pem --server-cert certs/server.pem --server-key certs/server.key \
  > "$LOG_DIR/server_tls_reject_test.log" 2>&1 &
SERVER_PID=$!
sleep 2

echo "[3/3] İstemci, sunucunun sertifikasını YANLIŞ (rogue) CA ile doğrulamaya çalışıyor..."
set +e
"$PY" -m src.fl_client --client-id "client_1" --server-address "$ADDRESS" \
  --ca-cert "$ROGUE_DIR/rogue_ca.pem" \
  > "$LOG_DIR/client_tls_reject_test.log" 2>&1
CLIENT_EXIT=$?
set -e

kill "$SERVER_PID" 2>/dev/null || true
wait "$SERVER_PID" 2>/dev/null || true

echo
echo "=== İstemci çıktısı ==="
cat "$LOG_DIR/client_tls_reject_test.log"

if [[ $CLIENT_EXIT -ne 0 ]]; then
  echo
  echo "SONUÇ: Beklendiği gibi bağlantı REDDEDİLDİ (istemci hata ile çıktı, exit=$CLIENT_EXIT)."
  exit 0
else
  echo
  echo "SONUÇ: BEKLENMEDİK - istemci yanlış CA'ya rağmen bağlanabildi! Bu bir güvenlik sorunu."
  exit 1
fi
