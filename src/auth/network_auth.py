"""İstemci kimlik doğrulamasını GERÇEK bir TCP soketi üzerinden yapar.

Protokol (satır-sonlu JSON, her mesaj bir satır):
  İstemci -> Sunucu : {"client_id": "client_1"}
  Sunucu  -> İstemci : {"challenge": "<hex nonce>"}
  İstemci -> Sunucu : {"signature": "<hex signature>"}
  Sunucu  -> İstemci : {"status": "ALLOWED"} veya {"status": "DENIED", "reason": "..."}

Flower'ın kendi bağlantısından ÖNCE çalışır: istemci süreci, bu kapıdan
ALLOWED almadan asıl Flower sunucusuna (gRPC) hiç bağlanmaz. Böylece
"sunucu yalnızca önceden kayıtlı istemcileri kabul eder" şartı gerçek bir
ağ soketi üzerinden, uçtan uca sağlanmış olur.
"""
import json
import logging
import secrets
import socket
import threading

from src.auth.server_auth import authenticate_client, load_registry
from src.auth.sign_verify import sign_challenge

logger = logging.getLogger("fl_server.network_auth")


def _recv_line(conn: socket.socket) -> dict:
    buf = b""
    while not buf.endswith(b"\n"):
        chunk = conn.recv(4096)
        if not chunk:
            break
        buf += chunk
    return json.loads(buf.decode("utf-8"))


def _send_line(conn: socket.socket, obj: dict) -> None:
    conn.sendall((json.dumps(obj) + "\n").encode("utf-8"))


def _handle_connection(conn: socket.socket, addr, registry: dict, registry_base_dir: str):
    try:
        req = _recv_line(conn)
        client_id = req.get("client_id", "<bilinmiyor>")

        challenge = secrets.token_hex(32).encode("utf-8")
        _send_line(conn, {"challenge": challenge.decode("utf-8")})

        resp = _recv_line(conn)
        signature = bytes.fromhex(resp["signature"])

        result = authenticate_client(client_id, challenge, signature, registry, registry_base_dir)

        if result.accepted:
            logger.info("AĞ-KABUL: %s (%s:%s) -> ALLOWED", client_id, addr[0], addr[1])
            _send_line(conn, {"status": "ALLOWED"})
        else:
            logger.warning("AĞ-RED: %s (%s:%s) -> DENIED (%s)", client_id, addr[0], addr[1], result.reason)
            _send_line(conn, {"status": "DENIED", "reason": result.reason})
    except Exception as exc:  # noqa: BLE001 - bağlantı hatalarını logla, sunucuyu düşürme
        logger.error("Bağlantı işlenirken hata (%s): %s", addr, exc)
    finally:
        conn.close()


def run_auth_server(host: str, port: int, registry_path: str, registry_base_dir: str, stop_event: threading.Event):
    registry = load_registry(registry_path)
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((host, port))
    sock.listen(8)
    sock.settimeout(0.5)
    logger.info("Ağ kimlik doğrulama sunucusu dinliyor: %s:%s", host, port)

    while not stop_event.is_set():
        try:
            conn, addr = sock.accept()
        except socket.timeout:
            continue
        t = threading.Thread(target=_handle_connection, args=(conn, addr, registry, registry_base_dir), daemon=True)
        t.start()

    sock.close()


def start_auth_server_background(host: str, port: int, registry_path: str, registry_base_dir: str) -> threading.Event:
    stop_event = threading.Event()
    t = threading.Thread(
        target=run_auth_server,
        args=(host, port, registry_path, registry_base_dir, stop_event),
        daemon=True,
    )
    t.start()
    return stop_event


def authenticate_over_network(host: str, port: int, client_id: str, private_key_path: str) -> tuple[bool, str]:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.connect((host, port))
        _send_line(sock, {"client_id": client_id})

        resp = _recv_line(sock)
        challenge = resp["challenge"].encode("utf-8")

        signature = sign_challenge(private_key_path, challenge)
        _send_line(sock, {"signature": signature.hex()})

        result = _recv_line(sock)
        if result["status"] == "ALLOWED":
            return True, "OK"
        return False, result.get("reason", "DENIED")
