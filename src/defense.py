"""Aşama E: toplulaştırma (aggregation) stratejileri.

fedavg_aggregate       -> ödevin varsayılan yöntemi (B, C, C2, D aşamalarında kullanılır).
coordinate_median_aggregate -> E6'da denenecek savunma: her ağırlık için istemciler
                                arasında eleman-bazlı medyan alır. Medyan, tek bir aşırı
                                (zehirli) değerden FedAvg'nin ortalamasına göre çok daha az
                                etkilenir - bu yüzden savunma olarak öneriliyor.
"""
import numpy as np

WeightList = list[np.ndarray]  # bir istemcinin/modelin katman katman ağırlıkları


def fedavg_aggregate(client_weights: list[WeightList], num_examples: list[int]) -> WeightList:
    total = sum(num_examples)
    num_layers = len(client_weights[0])
    aggregated = []
    for layer_idx in range(num_layers):
        weighted_sum = sum(
            client_weights[i][layer_idx] * (num_examples[i] / total)
            for i in range(len(client_weights))
        )
        aggregated.append(weighted_sum)
    return aggregated


def coordinate_median_aggregate(client_weights: list[WeightList]) -> WeightList:
    num_layers = len(client_weights[0])
    aggregated = []
    for layer_idx in range(num_layers):
        stacked = np.stack([client_weights[i][layer_idx] for i in range(len(client_weights))])
        aggregated.append(np.median(stacked, axis=0))
    return aggregated
