"""Aşama D: model zehirleme saldırısı - label flipping.

Kötü niyetli istemcinin kendi YEREL eğitim verisindeki 'Saldırı' etiketli
kayıtların bir kısmını 'Normal' olarak yeniden etiketlemesini simüle eder.
Doğrulama/test verisi bu fonksiyondan hiç geçmemeli (ödev şartı).
"""
import numpy as np
import pandas as pd


def flip_attack_labels_to_benign(
    df: pd.DataFrame,
    label_col: str,
    flip_ratio: float,
    seed: int,
    attack_value: int = 1,
    benign_value: int = 0,
) -> pd.DataFrame:
    """label_col == attack_value olan kayıtların flip_ratio kadarını benign_value yapar."""
    rng = np.random.default_rng(seed)
    df = df.copy()

    attack_idx = df.index[df[label_col] == attack_value].to_numpy()
    n_flip = int(round(len(attack_idx) * flip_ratio))
    flip_idx = rng.choice(attack_idx, size=n_flip, replace=False) if n_flip > 0 else np.array([], dtype=int)

    df.loc[flip_idx, label_col] = benign_value
    return df
