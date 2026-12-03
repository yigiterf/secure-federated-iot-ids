"""CICIoT2023 CSV'lerinden ortak 50.000 kayıtlık örneklemi ve train/val/test ayrımını üretir.

Akış:
  1. load_raw_csvs      -> ham CSV(ler)i oku
  2. to_binary_label    -> çok sınıflı saldırı etiketlerini Normal(0)/Saldırı(1) ikilisine indir
  3. sample_balanced    -> 25.000 normal + 25.000 saldırı, seed=42 ile rastgele seç
  4. split_train_val_test -> %80/%10/%10 (ayrımdan ÖNCE örneklem alınmış olmalı)
  5. fit_scaling_params -> SADECE train bölümünden ortalama/std hesapla (veri sızıntısını önlemek için)
"""
from pathlib import Path

import numpy as np
import pandas as pd


def load_raw_csvs(csv_paths: list[Path]) -> pd.DataFrame:
    frames = [pd.read_csv(p) for p in csv_paths]
    return pd.concat(frames, ignore_index=True)


def to_binary_label(df: pd.DataFrame, label_col: str, benign_values: set[str]) -> pd.DataFrame:
    """label_col'daki çok sınıflı değerleri (ör. 'BenignTraffic', 'DDoS-ICMP_Flood', ...)
    ikili bir sütuna (0 = Normal, 1 = Saldırı) çevirir. Orijinal sütun korunur, yeni
    sütun 'binary_label' olarak eklenir."""
    df = df.copy()
    df["binary_label"] = (~df[label_col].isin(benign_values)).astype(int)
    return df


def sample_balanced(df: pd.DataFrame, seed: int, benign_n: int, attack_n: int) -> pd.DataFrame:
    benign = df[df["binary_label"] == 0].sample(n=benign_n, random_state=seed)
    attack = df[df["binary_label"] == 1].sample(n=attack_n, random_state=seed)
    combined = pd.concat([benign, attack], ignore_index=True)
    return combined.sample(frac=1, random_state=seed).reset_index(drop=True)


def split_train_val_test(df: pd.DataFrame, seed: int, train_ratio: float, val_ratio: float):
    """Önce train/temp, sonra temp'i val/test olarak ikiye böler. Stratify ile her
    parçada normal/saldırı oranı korunur."""
    from sklearn.model_selection import train_test_split

    train_df, temp_df = train_test_split(
        df, train_size=train_ratio, random_state=seed, stratify=df["binary_label"]
    )
    relative_val = val_ratio / (1 - train_ratio)
    val_df, test_df = train_test_split(
        temp_df, train_size=relative_val, random_state=seed, stratify=temp_df["binary_label"]
    )
    return train_df.reset_index(drop=True), val_df.reset_index(drop=True), test_df.reset_index(drop=True)


def fit_scaling_params(train_df: pd.DataFrame, feature_cols: list[str]) -> dict:
    """Ölçekleme parametrelerini SADECE train_df'den hesaplar (val/test asla görülmez)."""
    means = train_df[feature_cols].mean()
    stds = train_df[feature_cols].std().replace(0, 1)  # sabit sütunlarda 0'a bölmeyi önler
    return {"mean": means.to_dict(), "std": stds.to_dict()}


def apply_scaling(df: pd.DataFrame, feature_cols: list[str], params: dict) -> pd.DataFrame:
    df = df.copy()
    mean = pd.Series(params["mean"])
    std = pd.Series(params["std"])
    df[feature_cols] = (df[feature_cols] - mean[feature_cols].values) / std[feature_cols].values
    return df
