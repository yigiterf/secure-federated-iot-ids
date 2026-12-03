"""Aşama A: merkezi (federe olmayan) MLP eğitimi - tüm veri tek yerde.

Gerçek veri gelene kadar --synthetic ile sahte/rastgele veri üretip boru
hattının (pipeline) uçtan uca çalıştığını doğrulayabiliriz. Gerçek veri
geldiğinde load_real_data() doldurulacak, geri kalan kod DEĞİŞMEYECEK.
"""
import argparse
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
import yaml
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score

from src.model import AttackDetectorMLP

ROOT = Path(__file__).resolve().parent.parent


def load_config(path: str = "configs/common_config.yaml") -> dict:
    with open(ROOT / path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def make_synthetic_data(seed: int, n_samples: int, n_features: int):
    """Sadece boru hattını test etmek için: rastgele özellikler + rastgele ikili etiket."""
    rng = np.random.default_rng(seed)
    X = rng.normal(size=(n_samples, n_features)).astype(np.float32)
    y = rng.integers(0, 2, size=n_samples).astype(np.float32)
    n = len(X)
    train_end = int(n * 0.8)
    val_end = int(n * 0.9)
    return (
        (X[:train_end], y[:train_end]),
        (X[train_end:val_end], y[train_end:val_end]),
        (X[val_end:], y[val_end:]),
    )


def load_real_data(config: dict):
    """TODO: gerçek veri (ortak 50.000 kayıtlık örneklem) gelince doldurulacak.
    data_prep.py'deki fonksiyonları çağırıp (X_train, y_train), (X_val, y_val),
    (X_test, y_test) döndürecek."""
    raise NotImplementedError("Gerçek veri henüz hazır değil. --synthetic kullanın.")


def evaluate(model: nn.Module, X: torch.Tensor, y: torch.Tensor) -> dict:
    model.eval()
    with torch.no_grad():
        logits = model(X)
        probs = torch.sigmoid(logits)
        preds = (probs >= 0.5).long().numpy()
    y_true = y.long().numpy()

    tn, fp, fn, tp = confusion_matrix(y_true, preds, labels=[0, 1]).ravel()
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0

    return {
        "accuracy": (preds == y_true).mean(),
        "precision": precision_score(y_true, preds, pos_label=1, zero_division=0),
        "attack_recall": recall_score(y_true, preds, pos_label=1, zero_division=0),
        "f1": f1_score(y_true, preds, pos_label=1, zero_division=0),
        "fpr": fpr,
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def train(config: dict, synthetic: bool, n_features: int = 20, n_samples: int = 2000):
    seed = config["seed"]
    torch.manual_seed(seed)

    if synthetic:
        (X_train, y_train), (X_val, y_val), (X_test, y_test) = make_synthetic_data(
            seed, n_samples, n_features
        )
    else:
        (X_train, y_train), (X_val, y_val), (X_test, y_test) = load_real_data(config)

    X_train_t = torch.tensor(X_train)
    y_train_t = torch.tensor(y_train)
    X_val_t = torch.tensor(X_val)
    y_val_t = torch.tensor(y_val)
    X_test_t = torch.tensor(X_test)
    y_test_t = torch.tensor(y_test)

    model = AttackDetectorMLP(input_dim=X_train_t.shape[1])
    optimizer = torch.optim.Adam(model.parameters(), lr=config["training"]["learning_rate"])
    criterion = nn.BCEWithLogitsLoss()
    batch_size = config["training"]["batch_size"]
    epochs = config["training"]["epochs_centralized"]

    n_train = len(X_train_t)
    start_time = time.time()

    for epoch in range(epochs):
        model.train()
        perm = torch.randperm(n_train)
        epoch_loss = 0.0
        for start in range(0, n_train, batch_size):
            idx = perm[start:start + batch_size]
            xb, yb = X_train_t[idx], y_train_t[idx]

            optimizer.zero_grad()
            logits = model(xb)
            loss = criterion(logits, yb)
            loss.backward()
            optimizer.step()
            epoch_loss += loss.item() * len(idx)

        epoch_loss /= n_train
        val_metrics = evaluate(model, X_val_t, y_val_t)
        print(
            f"Epoch {epoch + 1}/{epochs} - train_loss={epoch_loss:.4f} "
            f"- val_acc={val_metrics['accuracy']:.4f} val_attack_recall={val_metrics['attack_recall']:.4f}"
        )

    total_time = time.time() - start_time
    test_metrics = evaluate(model, X_test_t, y_test_t)

    print("\n=== Test sonuçları ===")
    for k, v in test_metrics.items():
        print(f"  {k}: {v}")
    print(f"Toplam eğitim süresi: {total_time:.2f} sn")

    return model, test_metrics, total_time


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthetic", action="store_true", help="Gerçek veri yerine sahte veriyle boru hattını test et")
    args = parser.parse_args()

    cfg = load_config()
    train(cfg, synthetic=args.synthetic)
