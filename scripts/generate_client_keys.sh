#!/usr/bin/env bash
# Aşama C2: 4 federe öğrenme istemcisi için ayrı Ed25519 anahtar çiftleri üretir.
# Ed25519 seçildi çünkü: (a) anahtarları küçük, (b) imzalama/doğrulama hızlı,
# (c) OpenSSL 3.x CLI'de doğrudan destekleniyor (ayrı bir Python paketine gerek yok).
#
# ÖZEL anahtarlar -> keys/  (asla git'e eklenmez, .gitignore'da)
# AÇIK anahtarlar -> certs/clients/  (git'e eklenir, sunucunun "yetkili istemciler" listesi bunlara dayanır)
set -euo pipefail

ROOT_DIR="$(dirname "$0")/.."
KEY_DIR="$ROOT_DIR/keys"
PUB_DIR="$ROOT_DIR/certs/clients"

mkdir -p "$KEY_DIR" "$PUB_DIR"

CLIENTS=("client_1" "client_2" "client_3" "client_4")

for client in "${CLIENTS[@]}"; do
  echo "[$client] Ed25519 anahtar çifti üretiliyor..."
  openssl genpkey -algorithm ed25519 -out "$KEY_DIR/${client}_private.pem"
  openssl pkey -in "$KEY_DIR/${client}_private.pem" -pubout -out "$PUB_DIR/${client}_public.pem"
  chmod 600 "$KEY_DIR/${client}_private.pem"
done

echo
echo "Tamamlandı."
echo "Özel anahtarlar (PAYLAŞILMAZ): $KEY_DIR"
echo "Açık anahtarlar (sunucuya kaydedilecek): $PUB_DIR"
