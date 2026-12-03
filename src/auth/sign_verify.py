"""Ed25519 imzalama/doğrulama - OpenSSL CLI'yi sarmalar (ekstra Python paketi gerekmez).

Flower'ın (veya herhangi bir istemci-sunucu bağlantısının) üstüne eklenen bu katman,
bir istemcinin iddia ettiği kimliğe gerçekten sahip olduğunu kanıtlamasını sağlar:
sunucu rastgele bir "meydan okuma" (challenge) gönderir, istemci bunu KENDİ özel
anahtarıyla imzalar, sunucu bu imzayı istemcinin KAYITLI açık anahtarıyla doğrular.
Özel anahtar hiçbir zaman ağ üzerinden gönderilmez; sadece imza gönderilir.
"""
import subprocess
import tempfile
from pathlib import Path


def sign_challenge(private_key_path: str, challenge: bytes) -> bytes:
    with tempfile.NamedTemporaryFile() as msg_f, tempfile.NamedTemporaryFile() as sig_f:
        msg_f.write(challenge)
        msg_f.flush()
        subprocess.run(
            [
                "openssl", "pkeyutl", "-sign",
                "-inkey", private_key_path,
                "-rawin", "-in", msg_f.name,
                "-out", sig_f.name,
            ],
            check=True,
            capture_output=True,
        )
        return Path(sig_f.name).read_bytes()


def verify_signature(public_key_path: str, challenge: bytes, signature: bytes) -> bool:
    with tempfile.NamedTemporaryFile() as msg_f, tempfile.NamedTemporaryFile() as sig_f:
        msg_f.write(challenge)
        msg_f.flush()
        sig_f.write(signature)
        sig_f.flush()
        result = subprocess.run(
            [
                "openssl", "pkeyutl", "-verify",
                "-pubin", "-inkey", public_key_path,
                "-rawin", "-in", msg_f.name,
                "-sigfile", sig_f.name,
            ],
            capture_output=True,
            text=True,
        )
        return result.returncode == 0
