#!/usr/bin/env python3
"""Ağ/işletim ölçümleri (föy madde 5): gönderilen/alınan veri miktarı ve çalışma süresi.

Yöntem:
  - Veri miktarı: captures/*.pcapng dosyalarından tshark ile paket başına
    (tcp.srcport, tcp.dstport, frame.len, tcp.len) okunur; sunucu portu
    kaynak/hedef olmasına göre yön (sunucu->istemci / istemci->sunucu) ayrılır.
    tcp.len = TCP yükü (uygulama verisi, TLS'te şifreli kayıtlar dahil),
    frame.len = kabloya çıkan çerçevenin tamamı (başlıklar dahil).
  - Kuramsal beklenti: modelin parametre sayısı x 4 bayt (float32) x aktarım sayısı.
  - Çalışma süresi: results/experiment_logs/*_server.log içindeki Flower özeti
    ("Run finished 10 round(s) in X s"); E1 için results/e1_centralized.json.
Çıktı: results/network_ops_measurements.json ve .md
"""
import json
import os
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")

CAPTURES = {
    "Şifresiz, 2 tur (kanıt)": ("captures/plaintext_capture.pcapng", 8089, 2),
    "TLS 1.3, 2 tur (kanıt)": ("captures/tls_capture.pcapng", 8449, 2),
    "Şifresiz, 10 tur": ("captures/plaintext_10rounds.pcapng", 8089, 10),
    "TLS 1.3, 10 tur": ("captures/tls_10rounds.pcapng", 8449, 10),
}
NUM_CLIENTS = 4
ANSI = re.compile(r"\x1b\[[0-9;]*m")
RUN_RE = re.compile(r"Run finished (\d+) round\(s\) in ([\d.]+)s")


def pcap_volume(path: str, server_port: int) -> dict:
    out = subprocess.run(
        ["tshark", "-r", str(ROOT / path), "-T", "fields",
         "-e", "tcp.srcport", "-e", "tcp.dstport", "-e", "frame.len", "-e", "tcp.len"],
        capture_output=True, text=True, check=True,
    ).stdout
    v = defaultdict(int)
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) < 4 or not parts[0] or not parts[1]:
            continue
        src, dst, flen = int(parts[0]), int(parts[1]), int(parts[2])
        plen = int(parts[3] or 0)
        v["packets"] += 1
        if src == server_port:
            v["s2c_wire"] += flen
            v["s2c_payload"] += plen
        elif dst == server_port:
            v["c2s_wire"] += flen
            v["c2s_payload"] += plen
    return dict(v)


def model_bytes() -> tuple[int, int]:
    from src.data_prep import load_official_config
    from src.model import AttackDetectorMLP

    cfg = load_official_config()
    model = AttackDetectorMLP(input_dim=cfg["preprocessing"]["input_dim"])
    n_params = sum(p.numel() for p in model.parameters())
    return n_params, n_params * 4


def runtimes() -> dict:
    groups = defaultdict(list)
    for log in sorted((ROOT / "results" / "experiment_logs").glob("*_server.log")):
        m = RUN_RE.search(ANSI.sub("", log.read_text(encoding="utf-8", errors="ignore")))
        if m:
            group = re.sub(r"_seed\d+_server$|_server$", "", log.stem)
            groups[group].append(float(m.group(2)))
    return {g: {"n": len(t), "mean": float(np.mean(t)), "std": float(np.std(t))} for g, t in groups.items()}


def kib(x: float) -> str:
    return f"{x / 1024:,.1f}"


if __name__ == "__main__":
    n_params, mbytes = model_bytes()
    vols = {name: {**pcap_volume(p, port), "rounds": r} for name, (p, port, r) in CAPTURES.items()}
    rt = runtimes()
    e1 = json.loads((ROOT / "results" / "e1_centralized.json").read_text(encoding="utf-8"))

    theory = {}
    for r in (2, 10):
        theory[r] = {"s2c": NUM_CLIENTS * r * mbytes, "c2s": (NUM_CLIENTS * r + 1) * mbytes}

    result = {
        "model_params": n_params, "model_bytes_float32": mbytes,
        "theory_payload_bytes": theory, "captures": vols, "runtime_seconds": rt,
        "e1_train_seconds": e1.get("train_time_seconds"),
    }
    (ROOT / "results" / "network_ops_measurements.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [f"Model: {n_params:,} parametre x 4 bayt (float32) = {kib(mbytes)} KiB / aktarım.\n",
             "| Yakalama | Paket | Sunucu→istemci yük (KiB) | İstemci→sunucu yük (KiB) | Toplam kablo (KiB) | Kuramsal yük s→i / i→s (KiB) |",
             "|---|---:|---:|---:|---:|---:|"]
    for name, v in vols.items():
        t = theory[v["rounds"]]
        lines.append(f"| {name} | {v['packets']} | {kib(v['s2c_payload'])} | {kib(v['c2s_payload'])} | "
                     f"{kib(v['s2c_wire'] + v['c2s_wire'])} | {kib(t['s2c'])} / {kib(t['c2s'])} |")
    p10, t10 = vols["Şifresiz, 10 tur"], vols["TLS 1.3, 10 tur"]
    wire_p = p10["s2c_wire"] + p10["c2s_wire"]
    wire_t = t10["s2c_wire"] + t10["c2s_wire"]
    lines.append(f"\nTLS'in 10 turluk toplam kablo trafiğine etkisi: {kib(wire_t - wire_p)} KiB "
                 f"(%{(wire_t - wire_p) / wire_p * 100:+.1f}).\n")

    lines += ["| Deney | n | Süre, 10 tur (sn) |", "|---|---:|---:|"]
    lines.append(f"| E1 merkezi eğitim (10 epoch) | 1 | {e1.get('train_time_seconds', float('nan')):.2f} |")
    for g in sorted(rt):
        s = rt[g]
        lines.append(f"| {g} | {s['n']} | {s['mean']:.1f} ± {s['std']:.1f} |" if s["n"] > 1
                     else f"| {g} | 1 | {s['mean']:.1f} |")
    out_md = ROOT / "results" / "network_ops_measurements.md"
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
