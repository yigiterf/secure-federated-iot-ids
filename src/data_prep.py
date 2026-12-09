"""Ortak veri paketini (data/FL_TLS_Ortak_Veri_v1) yükler ve istemcilere böler.

ÖNEMLİ: Bu paketin train/val/test ayrımı VE ölçekleme (mean/scale) parametreleri
hocanın ortak_yapilandirma.json dosyasında SABİTTİR. Burada hiçbir ayrım ya da
ölçekleme yeniden hesaplanmaz - sadece dosyadaki değerler okunup uygulanır.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

DATASET_ROOT = Path(__file__).resolve().parent.parent / "data" / "FL_TLS_Ortak_Veri_v1"


def load_official_config(root: Path = DATASET_ROOT) -> dict:
    with open(root / "ortak_yapilandirma.json", encoding="utf-8") as f:
        return json.load(f)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_integrity(cfg: dict, root: Path = DATASET_ROOT) -> None:
    for split, rel_path in cfg["dataset"]["files"].items():
        expected = cfg["dataset"]["sha256"][split]
        actual = _sha256(root / rel_path)
        if actual != expected:
            raise ValueError(f"Bütünlük hatası: {rel_path} beklenen SHA-256 ile eşleşmiyor!")


def apply_official_scaling(X: np.ndarray, cfg: dict) -> np.ndarray:
    """Hocanın verdiği sabit mean/scale değerleriyle z-skor ölçekleme uygular.
    Bu parametreler YENİDEN HESAPLANMAZ."""
    p = cfg["preprocessing"]
    mean = np.array([p["mean"][f] for f in p["features"]], dtype=np.float64)
    scale = np.array([p["scale"][f] for f in p["features"]], dtype=np.float64)
    return (np.asarray(X, dtype=np.float64) - mean) / scale


def load_split(split: str, cfg: dict, root: Path = DATASET_ROOT, scaled: bool = True):
    """split: 'train' | 'val' | 'test'. Dönüş: (X float32, y float32, df ham)."""
    df = pd.read_csv(root / cfg["dataset"]["files"][split])
    features = cfg["preprocessing"]["features"]
    X = df[features].to_numpy(dtype=np.float64)
    if scaled:
        X = apply_official_scaling(X, cfg)
    y = df[cfg["dataset"]["label_column"]].to_numpy(dtype=np.float32)
    return X.astype(np.float32), y, df


def partition_iid(train_df: pd.DataFrame, cfg: dict, seed: int) -> dict[int, pd.DataFrame]:
    """4 istemciye eşit pay (ör. 5000 Normal + 5000 Saldırı/istemci)."""
    rng = np.random.default_rng(seed)
    label_col = cfg["dataset"]["label_column"]
    iid_cfg = cfg["partitioning"]["iid"]
    n_normal, n_attack = iid_cfg["normal_per_client"], iid_cfg["attack_per_client"]

    normal_idx = rng.permutation(train_df.index[train_df[label_col] == 0].to_numpy())
    attack_idx = rng.permutation(train_df.index[train_df[label_col] == 1].to_numpy())

    clients = {}
    for i, client_id in enumerate([1, 2, 3, 4]):
        n_slice = normal_idx[i * n_normal:(i + 1) * n_normal]
        a_slice = attack_idx[i * n_attack:(i + 1) * n_attack]
        idx = np.concatenate([n_slice, a_slice])
        clients[client_id] = train_df.loc[idx].sample(frac=1, random_state=seed).reset_index(drop=True)
    return clients


def partition_non_iid(train_df: pd.DataFrame, cfg: dict, seed: int) -> dict[int, pd.DataFrame]:
    """ortak_yapilandirma.json -> partitioning.non_iid oranlarıyla dağıtır
    (istemci 1: %20 normal ... istemci 4: %80 normal, föydeki örnek oranlar)."""
    rng = np.random.default_rng(seed)
    label_col = cfg["dataset"]["label_column"]
    non_iid = cfg["partitioning"]["non_iid"]

    normal_pool = rng.permutation(train_df.index[train_df[label_col] == 0].to_numpy())
    attack_pool = rng.permutation(train_df.index[train_df[label_col] == 1].to_numpy())

    clients = {}
    n_cursor = a_cursor = 0
    for client_id in [1, 2, 3, 4]:
        n_count = non_iid["normal_counts"][str(client_id)]
        a_count = non_iid["attack_counts"][str(client_id)]
        n_slice = normal_pool[n_cursor:n_cursor + n_count]
        a_slice = attack_pool[a_cursor:a_cursor + a_count]
        n_cursor += n_count
        a_cursor += a_count
        idx = np.concatenate([n_slice, a_slice])
        clients[client_id] = train_df.loc[idx].sample(frac=1, random_state=seed).reset_index(drop=True)
    return clients


def client_features_labels(client_df: pd.DataFrame, cfg: dict):
    """Bir istemcinin bölünmüş DataFrame'inden ölçeklenmiş (X, y) üretir."""
    features = cfg["preprocessing"]["features"]
    X = apply_official_scaling(client_df[features].to_numpy(dtype=np.float64), cfg)
    y = client_df[cfg["dataset"]["label_column"]].to_numpy(dtype=np.float32)
    return X.astype(np.float32), y
