"""src/poisoning.py ve src/defense.py için SENTETİK (uydurma) veriyle sağlık testi.

Bu, ödevin asıl E5/E6 deneyi DEĞİLDİR (o gerçek CICIoT2023 verisi ve gerçek
federe eğitim gerektirir). Burada sadece iki şeyi doğruluyoruz:
  1) flip_attack_labels_to_benign doğru oranda ve sadece saldırı kayıtlarını çeviriyor mu?
  2) coordinate_median_aggregate, FedAvg'ye göre tek bir aşırı/zehirli istemciye karşı
     gerçekten daha dayanıklı mı? (Uydurma ağırlıklarla göstermelik bir deney.)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.defense import coordinate_median_aggregate, fedavg_aggregate
from src.poisoning import flip_attack_labels_to_benign


def test_label_flipping():
    print("=== 1) Label flipping testi (sentetik veri) ===")
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"Label": rng.choice([0, 1], size=1000, p=[0.5, 0.5])})
    n_attack_before = (df["Label"] == 1).sum()

    flipped = flip_attack_labels_to_benign(df, "Label", flip_ratio=0.3, seed=42)
    n_attack_after = (flipped["Label"] == 1).sum()

    expected_flipped = round(n_attack_before * 0.3)
    actual_flipped = n_attack_before - n_attack_after

    print(f"  Çevirmeden önce saldırı sayısı : {n_attack_before}")
    print(f"  Çevirdikten sonra saldırı sayısı: {n_attack_after}")
    print(f"  Beklenen çevrilen kayıt sayısı  : {expected_flipped}")
    print(f"  Gerçek çevrilen kayıt sayısı    : {actual_flipped}")
    assert actual_flipped == expected_flipped, "Çevrilen kayıt sayısı beklenenle uyuşmuyor!"

    # Normal (0) etiketli hiçbir kayıt değişmemiş olmalı
    benign_before = df[df["Label"] == 0].index
    assert (flipped.loc[benign_before, "Label"] == 0).all(), "Normal kayıtlar değişmemeli!"
    print("  SONUÇ: OK - sadece saldırı kayıtları, doğru oranda çevrildi.\n")


def test_robust_aggregation():
    print("=== 2) Toplulaştırma dayanıklılık testi (sentetik ağırlıklar) ===")
    rng = np.random.default_rng(1)

    # 4 "dürüst" istemciyi taklit eden, birbirine yakın ağırlık güncellemeleri
    honest = [[rng.normal(loc=0.0, scale=0.01, size=(4,)) for _ in range(2)] for _ in range(3)]

    # 1 "zehirli" istemci: ağırlıkları KASITLI olarak çok uç bir değere kaydırıyor
    poisoned = [np.full((4,), 50.0), np.full((4,), 50.0)]

    client_weights = honest + [poisoned]
    num_examples = [1000, 1000, 1000, 1000]  # eşit veri miktarı varsayımı

    fedavg_result = fedavg_aggregate(client_weights, num_examples)
    median_result = coordinate_median_aggregate(client_weights)

    fedavg_drift = np.abs(fedavg_result[0]).mean()
    median_drift = np.abs(median_result[0]).mean()

    print(f"  Dürüst istemcilerin ağırlıkları ~0'a yakın (ortalama |değer| çok küçük).")
    print(f"  Zehirli istemcinin ağırlığı     : 50.0 (uç değer)")
    print(f"  FedAvg sonucu  |ortalama değer| : {fedavg_drift:.4f}  <- zehirli istemciden etkilendi")
    print(f"  Medyan sonucu  |ortalama değer| : {median_drift:.4f}  <- çok daha az etkilendi")

    assert median_drift < fedavg_drift, "Medyan, FedAvg'den daha dayanıklı olmalıydı!"
    print("  SONUÇ: OK - coordinate-wise medyan, tek bir zehirli istemciye karşı FedAvg'den daha dayanıklı.\n")


if __name__ == "__main__":
    test_label_flipping()
    test_robust_aggregation()
    print("Tüm sağlık testleri geçti.")
