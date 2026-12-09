"""Sınıflandırma metrikleri - hem merkezi (Aşama A) hem federe (Aşama B-E)
değerlendirmede aynı fonksiyon kullanılır, tanım kaymasın diye."""
import torch
import torch.nn as nn
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score


def evaluate_classification(model: nn.Module, X: torch.Tensor, y: torch.Tensor) -> dict:
    model.eval()
    criterion = nn.BCEWithLogitsLoss()
    with torch.no_grad():
        logits = model(X)
        loss = criterion(logits, y).item()
        probs = torch.sigmoid(logits)
        preds = (probs >= 0.5).long().numpy()
    y_true = y.long().numpy()

    tn, fp, fn, tp = confusion_matrix(y_true, preds, labels=[0, 1]).ravel()
    fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0

    return {
        "loss": float(loss),
        "accuracy": float((preds == y_true).mean()),
        "precision": float(precision_score(y_true, preds, pos_label=1, zero_division=0)),
        "attack_recall": float(recall_score(y_true, preds, pos_label=1, zero_division=0)),
        "f1": float(f1_score(y_true, preds, pos_label=1, zero_division=0)),
        "fpr": float(fpr),
        "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }
