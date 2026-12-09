"""Aşama C2 kabul testleri - GERÇEK bir TCP soketi üzerinden (src/auth/network_auth.py).

scripts/test_auth.py'den farkı: orada doğrulama mantığı aynı Python sürecinde
(fonksiyon çağrısıyla) test edildi. Burada gerçekten bir TCP sunucusu açılıyor,
istemciler gerçekten bağlanıp mesajlaşıyor - "gerçek ağ soketleri üzerinden
istemci-sunucu iletişimi" şartını kimlik doğrulama için de sağlıyor.
"""
import logging
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.auth.network_auth import authenticate_over_network, start_auth_server_background

LOG_PATH = ROOT / "results" / "network_auth_test_log.txt"
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout), logging.FileHandler(LOG_PATH, mode="w")],
)
logger = logging.getLogger("test_network_auth")

HOST = "127.0.0.1"
PORT = 8321
KEYS_DIR = ROOT / "keys"
REGISTRY_PATH = str(ROOT / "configs" / "authorized_clients.json")


def make_rogue_keypair(tmp_dir: Path) -> Path:
    priv = tmp_dir / "rogue_private.pem"
    subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-out", str(priv)], check=True, capture_output=True)
    return priv


def run():
    results = []
    stop_event = start_auth_server_background(HOST, PORT, REGISTRY_PATH, str(ROOT))
    time.sleep(0.5)  # sunucunun dinlemeye başlamasını bekle

    try:
        logger.info("=== POZİTİF TESTLER: 4 kayıtlı istemci (gerçek TCP bağlantısı) ===")
        for i in [1, 2, 3, 4]:
            client_id = f"client_{i}"
            priv_path = str(KEYS_DIR / f"{client_id}_private.pem")
            allowed, reason = authenticate_over_network(HOST, PORT, client_id, priv_path)
            logger.info("%s -> allowed=%s reason=%s", client_id, allowed, reason)
            results.append((f"POZITIF-{client_id}", allowed, True))

        logger.info("=== NEGATIF TEST 1: kayıtsız 5. istemci (gerçek TCP bağlantısı) ===")
        with tempfile.TemporaryDirectory() as tmp:
            rogue_priv = make_rogue_keypair(Path(tmp))
            allowed, reason = authenticate_over_network(HOST, PORT, "client_5", str(rogue_priv))
            logger.info("client_5 -> allowed=%s reason=%s", allowed, reason)
            results.append(("NEGATIF-kayitsiz_istemci", allowed, False))

        logger.info("=== NEGATIF TEST 2: yanlış özel anahtar (client_2'nin anahtarıyla client_1 gibi davranma) ===")
        wrong_priv = str(KEYS_DIR / "client_2_private.pem")
        allowed, reason = authenticate_over_network(HOST, PORT, "client_1", wrong_priv)
        logger.info("client_1(yanlış anahtar) -> allowed=%s reason=%s", allowed, reason)
        results.append(("NEGATIF-yanlis_anahtar", allowed, False))

    finally:
        stop_event.set()

    # NEGATIF TEST 3 (yetkisi kaldırılmış istemci): revoked=true olan AYRI bir
    # registry dosyasıyla, AYRI bir sunucu örneği üzerinden test edilir.
    logger.info("=== NEGATIF TEST 3: yetkisi kaldırılmış istemci (ayrı sunucu, revoked registry) ===")
    import json

    with open(REGISTRY_PATH, encoding="utf-8") as f:
        registry = json.load(f)
    registry["client_3"]["revoked"] = True

    with tempfile.TemporaryDirectory() as tmp:
        revoked_registry_path = Path(tmp) / "revoked_registry.json"
        revoked_registry_path.write_text(json.dumps(registry), encoding="utf-8")

        stop_event2 = start_auth_server_background(HOST, PORT + 1, str(revoked_registry_path), str(ROOT))
        time.sleep(0.5)
        try:
            priv_path = str(KEYS_DIR / "client_3_private.pem")
            allowed, reason = authenticate_over_network(HOST, PORT + 1, "client_3", priv_path)
            logger.info("client_3(revoked) -> allowed=%s reason=%s", allowed, reason)
            results.append(("NEGATIF-yetkisi_kaldirilmis", allowed, False))
        finally:
            stop_event2.set()

    logger.info("=== SONUÇ TABLOSU ===")
    all_ok = True
    for name, actual, expected in results:
        ok = actual == expected
        all_ok &= ok
        logger.info("%-35s beklenen=%-5s gerçek=%-5s -> %s", name, expected, actual, "OK" if ok else "HATA")

    if all_ok:
        logger.info("TÜM TESTLER (gerçek TCP soketi üzerinden) BEKLENDİĞİ GİBİ SONUÇLANDI.")
    else:
        logger.error("BAZI TESTLER BEKLENENDEN FARKLI SONUÇLANDI.")
        sys.exit(1)


if __name__ == "__main__":
    run()
