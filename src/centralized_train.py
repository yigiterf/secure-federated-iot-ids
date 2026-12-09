"""Aşama A / E1: merkezi (federe olmayan) MLP eğitimi - tüm veri tek yerde.

Gerçek veri (data/FL_TLS_Ortak_Veri_v1) hazır olduğu için varsayılan mod artık
budur. --synthetic ile (veri bağımsız) boru hattı sağlık testi de yapılabilir.
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score

from src.data_prep import load_official_config, load_split, verify_integrity
from src.model import AttackDetectorMLP

ROOT = Path(__file__).resolve().parent.parent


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


def load_real_data(cfg: dict):
    verify_integrity(cfg)
    X_train, y_train, _ = load_split("train", cfg)
    X_val, y_val, _ = load_split("val", cfg)
    X_test, y_test, _ = load_split("test", cfg)
    return (X_train, y_train), (X_val, y_val), (X_test, y_test)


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
        "accuracy": float((preds == y_true).mean()),
        "precision": float(precision_score(y_true, preds, pos_label=1, zero_division=0)),
        "attack_recall": float(recall_score(y_true, preds, pos_label=1, zero_division=0)),
        "f1": float(f1_score(y_true, preds, pos_label=1, zero_division=0)),
        "fpr": float(fpr),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }


def train(cfg: dict, synthetic: bool, n_features: int = None, n_samples: int = 2000):
    ct = cfg["central_training"] if not synthetic else {
        "seed": 42, "learning_rate": 0.001, "batch_size": 128, "epochs": 10,
    }
    seed = ct["seed"]
    torch.manual_seed(seed)

    if synthetic:
        n_features = n_features or 20
        (X_train, y_train), (X_val, y_val), (X_test, y_test) = make_synthetic_data(
            seed, n_samples, n_features
        )
    else:
        (X_train, y_train), (X_val, y_val), (X_test, y_test) = load_real_data(cfg)

    X_train_t = torch.tensor(X_train)
    y_train_t = torch.tensor(y_train)
    X_val_t = torch.tensor(X_val)
    y_val_t = torch.tensor(y_val)
    X_test_t = torch.tensor(X_test)
    y_test_t = torch.tensor(y_test)

    model = AttackDetectorMLP(input_dim=X_train_t.shape[1])
    optimizer = torch.optim.Adam(model.parameters(), lr=ct["learning_rate"])
    criterion = nn.BCEWithLogitsLoss()
    batch_size = ct["batch_size"]
    epochs = ct["epochs"]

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

    print("\n=== Test sonuçları (E1) ===")
    for k, v in test_metrics.items():
        print(f"  {k}: {v}")
    print(f"Toplam eğitim süresi: {total_time:.2f} sn")

    return model, test_metrics, total_time


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthetic", action="store_true", help="Gerçek veri yerine sahte veriyle boru hattını test et")
    parser.add_argument("--save-results", default=None, help="Test metriklerini bu JSON dosyasına kaydet")
    args = parser.parse_args()

    cfg = {} if args.synthetic else load_official_config()
    model, test_metrics, total_time = train(cfg, synthetic=args.synthetic)

    if args.save_results:
        out_path = ROOT / args.save_results
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump({"test_metrics": test_metrics, "train_time_seconds": total_time}, f, indent=2, ensure_ascii=False)
        print(f"Sonuçlar kaydedildi: {out_path}")
