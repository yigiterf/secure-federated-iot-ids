#!/usr/bin/env bash
# Aşama B/C sağlık testi: 1 sunucu + 4 istemciyi GERÇEKTEN AYRI süreçler olarak
# başlatır (sentetik veriyle), birkaç federe turun koptan kopuksuz tamamlandığını
# doğrular. --tls verilirse sertifikalarla, verilmezse şifresiz (E2 tarzı) çalışır.
#
# Kullanım:
#   ./scripts/test_fl_local.sh            (şifresiz, hızlı sağlık testi)
#   ./scripts/test_fl_local.sh --tls      (TLS ile)
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"
PY="$ROOT_DIR/.venv/bin/python"
LOG_DIR="$ROOT_DIR/results/fl_local_test_logs"
mkdir -p "$LOG_DIR"
rm -f "$LOG_DIR"/*.log

ADDRESS="127.0.0.1:8080"
TLS_ARGS_SERVER=()
TLS_ARGS_CLIENT=()

if [[ "${1:-}" == "--tls" ]]; then
  echo "TLS modunda çalışılıyor."
  TLS_ARGS_SERVER=(--ca-cert certs/ca.pem --server-cert certs/server.pem --server-key certs/server.key)
  TLS_ARGS_CLIENT=(--ca-cert certs/ca.pem)
else
  echo "ŞİFRESİZ modda çalışılıyor (sadece izole sağlık testi için)."
fi

echo "[1/3] Sunucu başlatılıyor (num-rounds=2, hızlı test için)..."
"$PY" -m src.fl_server --server-address "$ADDRESS" --num-rounds 2 --num-clients 4 "${TLS_ARGS_SERVER[@]}" \
  > "$LOG_DIR/server.log" 2>&1 &
SERVER_PID=$!

sleep 2

echo "[2/3] 4 istemci ayrı süreçler olarak başlatılıyor..."
CLIENT_PIDS=()
for i in 1 2 3 4; do
  "$PY" -m src.fl_client --client-id "client_$i" --server-address "$ADDRESS" "${TLS_ARGS_CLIENT[@]}" \
    > "$LOG_DIR/client_$i.log" 2>&1 &
  CLIENT_PIDS+=($!)
done

echo "[3/3] Süreçlerin bitmesi bekleniyor..."
EXIT_CODE=0
wait "$SERVER_PID" || EXIT_CODE=$?
for pid in "${CLIENT_PIDS[@]}"; do
  wait "$pid" || EXIT_CODE=$?
done

echo
echo "=== Sunucu günlüğü (son 20 satır) ==="
tail -20 "$LOG_DIR/server.log"
echo
echo "=== client_1 günlüğü (son 10 satır) ==="
tail -10 "$LOG_DIR/client_1.log"

if [[ $EXIT_CODE -eq 0 ]]; then
  echo
  echo "SONUÇ: Tüm süreçler başarıyla tamamlandı."
else
  echo
  echo "SONUÇ: En az bir süreç hata ile çıktı (exit=$EXIT_CODE). Loglara bak: $LOG_DIR"
fi
exit $EXIT_CODE
