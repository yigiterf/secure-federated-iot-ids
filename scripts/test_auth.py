"""Aşama C2 kabul testleri: 4 pozitif + 3 negatif bağlantı senaryosu.

Çalıştırma:  .venv/bin/python scripts/test_auth.py
Çıktı hem ekrana hem de results/auth_test_log.txt dosyasına yazılır (teslim kanıtı).
"""
import logging
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.auth.server_auth import authenticate_client, load_registry
from src.auth.sign_verify import sign_challenge

LOG_PATH = ROOT / "results" / "auth_test_log.txt"
LOG_PATH.parent.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout), logging.FileHandler(LOG_PATH, mode="w")],
)
logger = logging.getLogger("test_auth")

REGISTRY_PATH = ROOT / "configs" / "authorized_clients.json"
KEYS_DIR = ROOT / "keys"
CHALLENGE = b"fl-server-challenge-2026-12-03"


def make_rogue_keypair(tmp_dir: Path) -> Path:
    """Kayıtlı olmayan 5. (sahte) bir istemci için anahtar üretir."""
    priv = tmp_dir / "rogue_private.pem"
    subprocess.run(["openssl", "genpkey", "-algorithm", "ed25519", "-out", str(priv)], check=True, capture_output=True)
    return priv


def run():
    registry = load_registry(str(REGISTRY_PATH))
    results = []

    logger.info("=== POZİTİF TESTLER: 4 kayıtlı istemci ===")
    for client_id in ["client_1", "client_2", "client_3", "client_4"]:
        priv_path = KEYS_DIR / f"{client_id}_private.pem"
        signature = sign_challenge(str(priv_path), CHALLENGE)
        result = authenticate_client(client_id, CHALLENGE, signature, registry, registry_base_dir=str(ROOT))
        results.append((f"POZITIF-{client_id}", result.accepted, True))

    logger.info("=== NEGATIF TEST 1: kayıtsız 5. istemci ===")
    with tempfile.TemporaryDirectory() as tmp:
        rogue_priv = make_rogue_keypair(Path(tmp))
        signature = sign_challenge(str(rogue_priv), CHALLENGE)
        result = authenticate_client("client_5", CHALLENGE, signature, registry, registry_base_dir=str(ROOT))
        results.append(("NEGATIF-kayitsiz_istemci", result.accepted, False))

    logger.info("=== NEGATIF TEST 2: yanlış özel anahtar (client_2'nin anahtarıyla client_1 gibi davranma) ===")
    wrong_priv = KEYS_DIR / "client_2_private.pem"
    signature = sign_challenge(str(wrong_priv), CHALLENGE)
    result = authenticate_client("client_1", CHALLENGE, signature, registry, registry_base_dir=str(ROOT))
    results.append(("NEGATIF-yanlis_anahtar", result.accepted, False))

    logger.info("=== NEGATIF TEST 3: yetkisi kaldırılmış istemci (client_3 revoked) ===")
    revoked_registry = {k: dict(v) for k, v in registry.items()}
    revoked_registry["client_3"]["revoked"] = True
    priv_path = KEYS_DIR / "client_3_private.pem"
    signature = sign_challenge(str(priv_path), CHALLENGE)
    result = authenticate_client("client_3", CHALLENGE, signature, revoked_registry, registry_base_dir=str(ROOT))
    results.append(("NEGATIF-yetkisi_kaldirilmis", result.accepted, False))

    logger.info("=== SONUÇ TABLOSU ===")
    all_ok = True
    for name, actual, expected in results:
        ok = actual == expected
        all_ok &= ok
        logger.info("%-35s beklenen=%-5s gerçek=%-5s -> %s", name, expected, actual, "OK" if ok else "HATA")

    if all_ok:
        logger.info("TÜM TESTLER BEKLENDİĞİ GİBİ SONUÇLANDI (4 pozitif + 3 negatif).")
    else:
        logger.error("BAZI TESTLER BEKLENENDEN FARKLI SONUÇLANDI.")
        sys.exit(1)


if __name__ == "__main__":
    run()
