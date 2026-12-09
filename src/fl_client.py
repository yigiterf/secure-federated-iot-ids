"""Aşama B/C/D: Flower istemci süreci.

Gerçek veriyle çalışır: train.csv'yi --distribution (iid/non_iid) ve --seed'e
göre 4 istemciye böler, bu istemcinin payını alır. --poison-flip-ratio > 0
verilirse (yalnızca 1 numaralı istemci için anlamlı; Aşama D), eğitimden önce
kendi yerel etiketlerinin bir kısmını kasıtlı olarak bozar.
"""
import argparse
import sys
from pathlib import Path

import flwr as fl
import torch
import torch.nn as nn

from src.data_prep import (
    client_features_labels,
    load_official_config,
    load_split,
    partition_iid,
    partition_non_iid,
    verify_integrity,
)
from src.fl_common import get_model_parameters, set_model_parameters
from src.model import AttackDetectorMLP
from src.poisoning import flip_attack_labels_to_benign

ROOT = Path(__file__).resolve().parent.parent


def load_client_data(client_id: int, distribution: str, seed: int, poison_flip_ratio: float, cfg: dict):
    verify_integrity(cfg)
    _, _, train_df = load_split("train", cfg, scaled=False)

    partitions = partition_iid(train_df, cfg, seed) if distribution == "iid" else partition_non_iid(train_df, cfg, seed)
    client_df = partitions[client_id]

    if poison_flip_ratio > 0:
        label_col = cfg["dataset"]["label_column"]
        n_attack_before = int((client_df[label_col] == 1).sum())
        client_df = flip_attack_labels_to_benign(client_df, label_col, poison_flip_ratio, seed=seed)
        n_attack_after = int((client_df[label_col] == 1).sum())
        print(
            f"[client_{client_id}] ZEHİRLENDİ: saldırı kayıtları {n_attack_before} -> {n_attack_after} "
            f"(oran=%{poison_flip_ratio * 100:.0f})"
        )

    X, y = client_features_labels(client_df, cfg)
    return X, y


class AttackDetectorClient(fl.client.NumPyClient):
    def __init__(self, client_id: int, cfg: dict, distribution: str, seed: int, poison_flip_ratio: float):
        self.client_id = client_id
        self.cfg = cfg
        n_features = cfg["preprocessing"]["input_dim"]
        self.model = AttackDetectorMLP(input_dim=n_features)

        X, y = load_client_data(client_id, distribution, seed, poison_flip_ratio, cfg)
        self.X = torch.tensor(X)
        self.y = torch.tensor(y)
        print(f"[client_{client_id}] yerel veri: {len(self.X)} kayıt (dağılım={distribution}, seed={seed})")

    def get_parameters(self, config):
        return get_model_parameters(self.model)

    def fit(self, parameters, config):
        set_model_parameters(self.model, parameters)
        fed = self.cfg["federated"]
        optimizer = torch.optim.Adam(self.model.parameters(), lr=fed["learning_rate"])
        criterion = nn.BCEWithLogitsLoss()
        batch_size = fed["batch_size"]
        local_epochs = fed["local_epochs"]

        self.model.train()
        n = len(self.X)
        for _ in range(local_epochs):
            perm = torch.randperm(n)
            for start in range(0, n, batch_size):
                idx = perm[start:start + batch_size]
                optimizer.zero_grad()
                loss = criterion(self.model(self.X[idx]), self.y[idx])
                loss.backward()
                optimizer.step()

        return get_model_parameters(self.model), n, {"client_id": self.client_id}

    def evaluate(self, parameters, config):
        set_model_parameters(self.model, parameters)
        criterion = nn.BCEWithLogitsLoss()
        self.model.eval()
        with torch.no_grad():
            logits = self.model(self.X)
            loss = criterion(logits, self.y).item()
            preds = (torch.sigmoid(logits) >= 0.5).float()
            acc = (preds == self.y).float().mean().item()
        return loss, len(self.X), {"accuracy": acc}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--client-id", type=int, required=True)
    parser.add_argument("--server-address", default="127.0.0.1:8080")
    parser.add_argument("--distribution", choices=["iid", "non_iid"], default="iid")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--poison-flip-ratio", type=float, default=0.0)
    parser.add_argument("--ca-cert", default=None, help="TLS kullanılacaksa certs/ca.pem yolu")
    parser.add_argument("--private-key", default=None, help="Verilirse, Flower'a bağlanmadan önce --auth-port'taki sunucuda imzalı kimlik kanıtlanır (Aşama C2)")
    parser.add_argument("--auth-host", default=None, help="Verilmezse --server-address'in host kısmı kullanılır")
    parser.add_argument("--auth-port", type=int, default=None)
    args = parser.parse_args()

    if args.private_key and args.auth_port is not None:
        from src.auth.network_auth import authenticate_over_network

        auth_host = args.auth_host or args.server_address.split(":")[0]
        client_id_str = f"client_{args.client_id}"
        allowed, reason = authenticate_over_network(auth_host, args.auth_port, client_id_str, args.private_key)
        if not allowed:
            print(f"[{client_id_str}] KİMLİK DOĞRULAMA REDDEDİLDİ: {reason} - Flower'a bağlanılmayacak.")
            sys.exit(1)
        print(f"[{client_id_str}] Kimlik doğrulama BAŞARILI, Flower sunucusuna bağlanılıyor...")

    cfg = load_official_config()
    client = AttackDetectorClient(args.client_id, cfg, args.distribution, args.seed, args.poison_flip_ratio)

    root_certificates = Path(args.ca_cert).read_bytes() if args.ca_cert else None

    fl.client.start_numpy_client(
        server_address=args.server_address,
        client=client,
        root_certificates=root_certificates,
    )
