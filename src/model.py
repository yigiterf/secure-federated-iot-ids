import torch.nn as nn


class AttackDetectorMLP(nn.Module):
    """Ödevde tanımlanan mimari: giriş -> 64 -> 32 -> 1 (ReLU ara katmanlarda).

    Çıkış tek bir "logit" (henüz 0-1 arasına sıkıştırılmamış ham sayı).
    Eğitimde BCEWithLogitsLoss kullanılacağı için burada sigmoid UYGULANMAZ;
    sigmoid'i kayıp fonksiyonu kendi içinde uyguluyor (sayısal olarak daha kararlı).
    """

    def __init__(self, input_dim: int):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, 64),
            nn.ReLU(),
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Linear(32, 1),
        )

    def forward(self, x):
        return self.net(x).squeeze(-1)
