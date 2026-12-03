#!/usr/bin/env bash
# Aşama C: koordinatör sunucu için kendi "güven zincirimizi" (CA + sunucu sertifikası)
# üretir. Sadece laboratuvar/ödev amaçlıdır — gerçek bir ortamda kullanılmamalıdır.
#
# Üretilenler certs/ klasörüne yazılır:
#   ca.key        -> CA'nın ÖZEL anahtarı (asla paylaşılmaz/commit edilmez)
#   ca.pem        -> CA'nın sertifikası (herkese açık, istemciler buna güvenecek)
#   server.key    -> sunucunun ÖZEL anahtarı (asla paylaşılmaz/commit edilmez)
#   server.pem    -> CA tarafından imzalanmış sunucu sertifikası
set -euo pipefail

CERT_DIR="$(dirname "$0")/../certs"
mkdir -p "$CERT_DIR"
cd "$CERT_DIR"

DAYS=365

echo "[1/4] CA özel anahtarı üretiliyor..."
openssl genrsa -out ca.key 4096

echo "[2/4] Kendi kendine imzalı CA sertifikası üretiliyor..."
openssl req -x509 -new -nodes -key ca.key -sha256 -days "$DAYS" \
  -subj "/CN=SecureFedIDS-CA" \
  -out ca.pem

echo "[3/4] Sunucu özel anahtarı ve imza isteği (CSR) üretiliyor..."
openssl genrsa -out server.key 4096
openssl req -new -key server.key \
  -subj "/CN=localhost" \
  -out server.csr

cat > server_ext.cnf <<EOF
subjectAltName = DNS:localhost,IP:127.0.0.1
EOF

echo "[4/4] Sunucu sertifikası CA ile imzalanıyor..."
openssl x509 -req -in server.csr -CA ca.pem -CAkey ca.key -CAcreateserial \
  -out server.pem -days "$DAYS" -sha256 -extfile server_ext.cnf

rm -f server.csr server_ext.cnf ca.srl

chmod 600 ca.key server.key

echo
echo "Tamamlandı. certs/ içinde:"
ls -la
echo
echo "ÖNEMLİ: ca.key ve server.key asla git'e eklenmeyecek (.gitignore zaten engelliyor)."
