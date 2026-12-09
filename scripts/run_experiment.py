#!/usr/bin/env python3
"""E2-E6 deney matrisini çalıştırır. Her koşu, 1 sunucu + 4 istemciyi GERÇEKTEN
ayrı işletim sistemi süreci olarak başlatır (subprocess.Popen), biter, sonucu
results/experiments/<isim>.json dosyasına yazar.

Tek bir koşu:
    python scripts/run_experiment.py run --name E3_seed42 --distribution iid --tls --seed 42

Tüm matris (E2-E6, E3-E6 için 3 tohum, E5/E6 için 3 oran):
    python scripts/run_experiment.py matrix
"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = str(ROOT / ".venv" / "bin" / "python")
LOG_DIR = ROOT / "results" / "experiment_logs"
RESULTS_DIR = ROOT / "results" / "experiments"


def run_once(*, name, distribution, tls, strategy, poison_ratio, seed, address):
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    results_path = f"results/experiments/{name}.json"

    server_args = [
        PY, "-m", "src.fl_server",
        "--server-address", address,
        "--num-clients", "4",
        "--strategy", strategy,
        "--results-path", results_path,
    ]
    client_common = ["--server-address", address, "--distribution", distribution, "--seed", str(seed)]

    if tls:
        server_args += ["--ca-cert", "certs/ca.pem", "--server-cert", "certs/server.pem", "--server-key", "certs/server.key"]
        client_common = client_common + ["--ca-cert", "certs/ca.pem"]

    print(f"\n=== Çalıştırılıyor: {name} (distribution={distribution}, tls={tls}, strategy={strategy}, "
          f"poison_ratio={poison_ratio}, seed={seed}) ===")

    # Model çok küçük; GPU'ya hiç gerek yok. CUDA_VISIBLE_DEVICES="" ile bu süreçlerin
    # makinedeki GPU'yu (başka bir işin kullanıyor olabileceği GPU'yu) hiç görmemesini
    # sağlıyoruz - aksi halde 5 eşzamanlı süreç aynı GPU belleğine erişmeye çalışıp
    # CUDA_ERROR_OUT_OF_MEMORY ile çökebiliyor.
    cpu_only_env = {**os.environ, "CUDA_VISIBLE_DEVICES": ""}

    server_log = open(LOG_DIR / f"{name}_server.log", "w", encoding="utf-8")
    server_proc = subprocess.Popen(server_args, cwd=ROOT, stdout=server_log, stderr=subprocess.STDOUT, env=cpu_only_env)
    time.sleep(2)

    client_procs, client_logs = [], []
    for cid in [1, 2, 3, 4]:
        args = [PY, "-m", "src.fl_client", "--client-id", str(cid)] + client_common
        if cid == 1 and poison_ratio > 0:
            args += ["--poison-flip-ratio", str(poison_ratio)]
        log_f = open(LOG_DIR / f"{name}_client{cid}.log", "w", encoding="utf-8")
        client_logs.append(log_f)
        client_procs.append(subprocess.Popen(args, cwd=ROOT, stdout=log_f, stderr=subprocess.STDOUT, env=cpu_only_env))

    server_proc.wait()
    for p in client_procs:
        p.wait()
    server_log.close()
    for f in client_logs:
        f.close()

    ok = server_proc.returncode == 0 and all(p.returncode == 0 for p in client_procs)
    status = "OK" if ok else "HATA"
    print(f"  -> {status} (sunucu exit={server_proc.returncode}, istemci exit'leri={[p.returncode for p in client_procs]})")
    if not ok:
        print(f"  Loglara bak: {LOG_DIR}/{name}_*.log")
    return ok


def build_matrix():
    """E2-E6 deney matrisini (ortak_yapilandirma.json'a uygun) üretir."""
    runs = []

    # E2: IID, şifresiz, yalnızca izole karşılaştırma - tek seferlik
    runs.append(dict(name="E2_plaintext_iid", distribution="iid", tls=False, strategy="fedavg", poison_ratio=0.0, seed=42))

    # E3: IID, TLS - 3 tohum
    for seed in (42, 43, 44):
        runs.append(dict(name=f"E3_iid_tls_seed{seed}", distribution="iid", tls=True, strategy="fedavg", poison_ratio=0.0, seed=seed))

    # E4: Non-IID, TLS - 3 tohum
    for seed in (42, 43, 44):
        runs.append(dict(name=f"E4_noniid_tls_seed{seed}", distribution="non_iid", tls=True, strategy="fedavg", poison_ratio=0.0, seed=seed))

    # E5: IID, TLS, zehirli istemci 1, 3 oran x 3 tohum
    for ratio in (0.3, 0.6, 1.0):
        for seed in (42, 43, 44):
            runs.append(dict(
                name=f"E5_poison{int(ratio * 100)}_seed{seed}",
                distribution="iid", tls=True, strategy="fedavg", poison_ratio=ratio, seed=seed,
            ))

    # E6: IID, TLS, zehirli istemci 1, medyan savunma, 3 oran x 3 tohum
    for ratio in (0.3, 0.6, 1.0):
        for seed in (42, 43, 44):
            runs.append(dict(
                name=f"E6_defense_poison{int(ratio * 100)}_seed{seed}",
                distribution="iid", tls=True, strategy="median", poison_ratio=ratio, seed=seed,
            ))

    return runs


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_run = sub.add_parser("run")
    p_run.add_argument("--name", required=True)
    p_run.add_argument("--distribution", choices=["iid", "non_iid"], default="iid")
    p_run.add_argument("--tls", action="store_true")
    p_run.add_argument("--strategy", choices=["fedavg", "median"], default="fedavg")
    p_run.add_argument("--poison-ratio", type=float, default=0.0)
    p_run.add_argument("--seed", type=int, default=42)
    p_run.add_argument("--address", default="127.0.0.1:8099")

    p_matrix = sub.add_parser("matrix")
    p_matrix.add_argument("--resume", action="store_true", help="results/experiments/<isim>.json zaten varsa o koşuyu atla")

    args = parser.parse_args()

    if args.cmd == "run":
        ok = run_once(
            name=args.name, distribution=args.distribution, tls=args.tls,
            strategy=args.strategy, poison_ratio=args.poison_ratio, seed=args.seed,
            address=args.address,
        )
        sys.exit(0 if ok else 1)

    elif args.cmd == "matrix":
        runs = build_matrix()
        if args.resume:
            before = len(runs)
            runs = [r for r in runs if not (RESULTS_DIR / f"{r['name']}.json").exists()]
            print(f"--resume: {before - len(runs)} koşu zaten tamamlanmış, atlanıyor.")
        print(f"Toplam {len(runs)} koşu çalıştırılacak.")
        failures = []
        for i, run_cfg in enumerate(runs):
            ok = run_once(address="127.0.0.1:8099", **run_cfg)
            if not ok:
                failures.append(run_cfg["name"])

        print(f"\n=== MATRİS TAMAMLANDI: {len(runs) - len(failures)}/{len(runs)} başarılı ===")
        if failures:
            print("Başarısız koşular:", failures)
            sys.exit(1)
