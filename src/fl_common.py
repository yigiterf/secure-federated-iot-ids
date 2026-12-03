"""Flower istemci/sunucu arasında paylaşılan yardımcı fonksiyonlar.

Flower, model ağırlıklarını PyTorch'un kendi formatında değil, numpy dizilerinin
düz bir listesi (ndarrays) olarak taşır. Bu yüzden PyTorch <-> Flower arasında
gidiş-dönüş yapan iki küçük dönüştürücüye ihtiyacımız var.
"""
import numpy as np
import torch

from src.model import AttackDetectorMLP


def get_model_parameters(model: AttackDetectorMLP) -> list[np.ndarray]:
    return [val.cpu().numpy() for val in model.state_dict().values()]


def set_model_parameters(model: AttackDetectorMLP, parameters: list[np.ndarray]) -> None:
    keys = model.state_dict().keys()
    state_dict = {k: torch.tensor(v) for k, v in zip(keys, parameters)}
    model.load_state_dict(state_dict, strict=True)
