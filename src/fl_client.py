"""Aşama B/C: Flower istemci süreci.

Her istemci kendi (şimdilik sentetik, veri gelince gerçek) yerel verisiyle
AttackDetectorMLP'yi eğitir; ham veriyi DEĞİL, sadece model ağırlıklarını
sunucuya gönderir. --poison-flip-ratio verilirse (Aşama D), eğitimden önce
kendi yerel etiketlerinin bir kısmını kasıtlı olarak bozar.
"""
import argparse
from pathlib import Path

import flwr as fl
import numpy as np
import torch
import torch.nn as nn
import yaml

from src.fl_common import get_model_parameters, set_model_parameters
from src.model import AttackDetectorMLP
from src.poisoning import flip_attack_labels_to_benign

ROOT = Path(__file__).resolve().parent.parent


def load_config(path: str = "configs/common_config.yaml") -> dict:
    with open(ROOT / path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def make_synthetic_client_data(client_seed: int, n_samples: int, n_features: int):
    """TODO: gerçek veri gelince, bu istemcinin payına düşen CICIoT2023 alt kümesiyle
    değiştirilecek (IID/Non-IID bölme data_prep.py üzerinden yapılacak)."""
    rng = np.random.default_rng(client_seed)
    X = rng.normal(size=(n_samples, n_features)).astype(np.float32)
    y = rng.integers(0, 2, size=n_samples).astype(np.float32)
    return X, y


class AttackDetectorClient(fl.client.NumPyClient):
    def __init__(self, client_id: str, config: dict, n_features: int, poison_flip_ratio: float = 0.0):
        self.client_id = client_id
        self.config = config
        self.model = AttackDetectorMLP(input_dim=n_features)

        seed = config["seed"] + hash(client_id) % 1000
        X, y = make_synthetic_client_data(seed, n_samples=500, n_features=n_features)

        if poison_flip_ratio > 0:
            import pandas as pd

            df = pd.DataFrame({"y": y})
            df = flip_attack_labels_to_benign(df, "y", poison_flip_ratio, seed=seed)
            y = df["y"].to_numpy()
            print(f"[{client_id}] ZEHİRLENDİ: etiketlerin %{poison_flip_ratio * 100:.0f}'i çevrildi")

        self.X = torch.tensor(X)
        self.y = torch.tensor(y)

    def get_parameters(self, config):
        return get_model_parameters(self.model)

    def fit(self, parameters, config):
        set_model_parameters(self.model, parameters)
        optimizer = torch.optim.Adam(self.model.parameters(), lr=self.config["training"]["learning_rate"])
        criterion = nn.BCEWithLogitsLoss()
        batch_size = self.config["training"]["batch_size"]
        local_epochs = self.config["training"]["local_epochs_per_round"]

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
    parser.add_argument("--client-id", required=True)
    parser.add_argument("--server-address", default="127.0.0.1:8080")
    parser.add_argument("--n-features", type=int, default=20)
    parser.add_argument("--poison-flip-ratio", type=float, default=0.0)
    parser.add_argument("--ca-cert", default=None, help="TLS kullanılacaksa certs/ca.pem yolu")
    args = parser.parse_args()

    cfg = load_config()
    client = AttackDetectorClient(args.client_id, cfg, args.n_features, args.poison_flip_ratio)

    root_certificates = Path(args.ca_cert).read_bytes() if args.ca_cert else None

    fl.client.start_numpy_client(
        server_address=args.server_address,
        client=client,
        root_certificates=root_certificates,
    )
