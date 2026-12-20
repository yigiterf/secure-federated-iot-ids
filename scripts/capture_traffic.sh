#!/usr/bin/env bash
# Aşama C: Wireshark/tshark ile şifresiz ve TLS trafiğini kaydeder.
#
# Kullanım:
#   ./scripts/capture_traffic.sh plaintext
#   ./scripts/capture_traffic.sh tls
set -euo pipefail

MODE="${1:?Kullanım: $0 plaintext|tls}"
ROUNDS="${ROUNDS:-2}"
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"
PY="$ROOT_DIR/.venv/bin/python"
export CUDA_VISIBLE_DEVICES=""

mkdir -p captures

if [[ "$MODE" == "plaintext" ]]; then
  ADDRESS="127.0.0.1:8089"
  PORT=8089
  PCAP="captures/plaintext_capture.pcapng"; [[ "$ROUNDS" != "2" ]] && PCAP="captures/plaintext_${ROUNDS}rounds.pcapng"
  SERVER_EXTRA=()
  CLIENT_EXTRA=()
elif [[ "$MODE" == "tls" ]]; then
  ADDRESS="127.0.0.1:8449"
  PORT=8449
  PCAP="captures/tls_capture.pcapng"; [[ "$ROUNDS" != "2" ]] && PCAP="captures/tls_${ROUNDS}rounds.pcapng"
  SERVER_EXTRA=(--ca-cert certs/ca.pem --server-cert certs/server.pem --server-key certs/server.key)
  CLIENT_EXTRA=(--ca-cert certs/ca.pem)
else
  echo "Bilinmeyen mod: $MODE (plaintext|tls olmalı)"
  exit 1
fi

echo "[1/4] tshark loopback üzerinde port $PORT'u dinlemeye başlıyor -> $PCAP"
sg wireshark -c "tshark -i lo -f 'tcp port $PORT' -w '$PCAP' -q" &
TSHARK_PID=$!
sleep 2

echo "[2/4] Sunucu başlatılıyor (num-rounds=$ROUNDS)..."
"$PY" -m src.fl_server --server-address "$ADDRESS" --num-rounds "$ROUNDS" --num-clients 4 "${SERVER_EXTRA[@]}" \
  > "/tmp/capture_${MODE}_server.log" 2>&1 &
SERVER_PID=$!
sleep 2

echo "[3/4] 4 istemci başlatılıyor..."
CLIENT_PIDS=()
for i in 1 2 3 4; do
  "$PY" -m src.fl_client --client-id "$i" --server-address "$ADDRESS" "${CLIENT_EXTRA[@]}" \
    > "/tmp/capture_${MODE}_client$i.log" 2>&1 &
  CLIENT_PIDS+=($!)
done

wait "$SERVER_PID" || true
for pid in "${CLIENT_PIDS[@]}"; do
  wait "$pid" || true
done

sleep 1
echo "[4/4] tshark durduruluyor..."
pkill -INT -f "tshark -i lo -f" 2>/dev/null || true
sleep 1
wait "$TSHARK_PID" 2>/dev/null || true

echo
echo "=== Yakalanan paket özeti ($PCAP) ==="
tshark -r "$PCAP" -q -z io,phs 2>/dev/null | head -30

echo
echo "=== İlk 15 paket (özet) ==="
if [[ "$MODE" == "plaintext" ]]; then
  tshark -r "$PCAP" -d "tcp.port==$PORT,http2" -c 15 2>/dev/null
else
  tshark -r "$PCAP" -c 15 2>/dev/null
fi

echo
echo "Kaydedildi: $PCAP"
