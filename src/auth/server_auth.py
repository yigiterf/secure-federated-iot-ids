"""Sunucu tarafı: 'yetkili istemciler' kaydını okur ve bağlanan bir istemcinin
kimlik kanıtını (challenge + signature) bu kayda göre doğrular.

Reddedilme sebepleri (ödevin istediği 3 negatif senaryoya karşılık gelir):
  - UNKNOWN_CLIENT   -> kayıtsız istemci (örn. 5. istemci)
  - REVOKED          -> yetkisi kaldırılmış istemci
  - BAD_SIGNATURE    -> yanlış özel anahtarla imzalanmış / bozuk imza
"""
import json
import logging
from pathlib import Path

from src.auth.sign_verify import verify_signature

logger = logging.getLogger("fl_server.auth")


class AuthResult:
    def __init__(self, accepted: bool, reason: str):
        self.accepted = accepted
        self.reason = reason

    def __repr__(self):
        return f"AuthResult(accepted={self.accepted}, reason={self.reason!r})"


def load_registry(registry_path: str) -> dict:
    with open(registry_path, encoding="utf-8") as f:
        return json.load(f)


def authenticate_client(
    client_id: str,
    challenge: bytes,
    signature: bytes,
    registry: dict,
    registry_base_dir: str = ".",
) -> AuthResult:
    entry = registry.get(client_id)

    if entry is None:
        logger.warning("RED: %s kayıtlı istemciler listesinde yok (UNKNOWN_CLIENT)", client_id)
        return AuthResult(False, "UNKNOWN_CLIENT")

    if entry.get("revoked", False):
        logger.warning("RED: %s yetkisi kaldırılmış (REVOKED)", client_id)
        return AuthResult(False, "REVOKED")

    public_key_path = str(Path(registry_base_dir) / entry["public_key_path"])
    if not verify_signature(public_key_path, challenge, signature):
        logger.warning("RED: %s için imza doğrulanamadı (BAD_SIGNATURE)", client_id)
        return AuthResult(False, "BAD_SIGNATURE")

    logger.info("KABUL: %s kimliğini başarıyla kanıtladı", client_id)
    return AuthResult(True, "OK")
