#!/usr/bin/env python3
"""Rapor için grafikleri üretir: tur bazlı öğrenme eğrileri, E1 karışıklık
matrisi, ve E3-E6 karşılaştırma çubuk grafiği (ortalama±std)."""
import json
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
FIG_DIR = ROOT / "report" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

ROUND_RE = re.compile(r"\[ROUND (\d+)\] val: loss=([\d.]+) acc=([\d.]+) attack_recall=([\d.]+) fpr=([\d.]+)")


def parse_round_log(log_path: Path):
    rounds, loss, acc, recall, fpr = [], [], [], [], []
    for line in log_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        m = ROUND_RE.search(line)
        if m:
            rounds.append(int(m.group(1)))
            loss.append(float(m.group(2)))
            acc.append(float(m.group(3)))
            recall.append(float(m.group(4)))
            fpr.append(float(m.group(5)))
    return rounds, loss, acc, recall, fpr


def plot_learning_curves():
    series = {
        "Temiz (E3, IID+TLS)": "E3_iid_tls_seed42_server.log",
        "Zehirli %100 (E5)": "E5_poison100_seed42_server.log",
        "Zehirli %100 + Savunma (E6)": "E6_defense_poison100_seed42_server.log",
    }

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    for label, fname in series.items():
        rounds, loss, acc, recall, fpr = parse_round_log(ROOT / "results" / "experiment_logs" / fname)
        axes[0].plot(rounds, acc, marker="o", markersize=3, label=label)
        axes[1].plot(rounds, recall, marker="o", markersize=3, label=label)

    axes[0].set_xlabel("Federe tur")
    axes[0].set_ylabel("Doğrulama (val) Accuracy")
    axes[0].set_title("Tur Bazlı Accuracy")
    axes[0].grid(alpha=0.3)
    axes[0].legend(fontsize=8)

    axes[1].set_xlabel("Federe tur")
    axes[1].set_ylabel("Doğrulama (val) Attack Recall")
    axes[1].set_title("Tur Bazlı Attack Recall")
    axes[1].grid(alpha=0.3)
    axes[1].legend(fontsize=8)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "learning_curves.png", dpi=150)
    plt.close(fig)
    print("Kaydedildi: learning_curves.png")


def plot_e1_confusion_matrix():
    with open(ROOT / "results" / "e1_centralized.json", encoding="utf-8") as f:
        cm = json.load(f)["test_metrics"]["confusion_matrix"]

    matrix = np.array([[cm["tn"], cm["fp"]], [cm["fn"], cm["tp"]]])
    fig, ax = plt.subplots(figsize=(4, 3.6))
    im = ax.imshow(matrix, cmap="Blues")
    ax.set_xticks([0, 1])
    ax.set_yticks([0, 1])
    ax.set_xticklabels(["Normal\n(tahmin)", "Saldırı\n(tahmin)"])
    ax.set_yticklabels(["Normal (gerçek)", "Saldırı (gerçek)"])
    for i in range(2):
        for j in range(2):
            ax.text(j, i, str(matrix[i, j]), ha="center", va="center",
                     color="white" if matrix[i, j] > matrix.max() / 2 else "black", fontsize=12)
    ax.set_title("E1 - Merkezi Model Karışıklık Matrisi (test)")
    fig.colorbar(im, fraction=0.046, pad=0.04)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "e1_confusion_matrix.png", dpi=150)
    plt.close(fig)
    print("Kaydedildi: e1_confusion_matrix.png")


def plot_comparison_bars():
    with open(ROOT / "results" / "summary.json", encoding="utf-8") as f:
        summary = json.load(f)

    groups = ["E3_iid_tls", "E4_noniid_tls", "E5_poison30", "E5_poison60", "E5_poison100",
              "E6_defense_poison30", "E6_defense_poison60", "E6_defense_poison100"]
    labels = ["E3\nIID", "E4\nNon-IID", "E5\n%30", "E5\n%60", "E5\n%100",
              "E6\n%30", "E6\n%60", "E6\n%100"]

    recalls = [summary[g]["attack_recall_mean"] for g in groups]
    recall_stds = [summary[g]["attack_recall_std"] for g in groups]
    fprs = [summary[g]["fpr_mean"] for g in groups]
    fpr_stds = [summary[g]["fpr_std"] for g in groups]

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    colors = ["#4C72B0"] * 2 + ["#DD8452"] * 3 + ["#55A868"] * 3

    axes[0].bar(labels, recalls, yerr=recall_stds, color=colors, capsize=3)
    axes[0].set_ylabel("Attack Recall (test)")
    axes[0].set_ylim(0.97, 0.985)
    axes[0].set_title("Attack Recall Karşılaştırması")
    axes[0].grid(axis="y", alpha=0.3)

    axes[1].bar(labels, fprs, yerr=fpr_stds, color=colors, capsize=3)
    axes[1].set_ylabel("FPR (test)")
    axes[1].set_title("FPR Karşılaştırması")
    axes[1].grid(axis="y", alpha=0.3)

    fig.tight_layout()
    fig.savefig(FIG_DIR / "e3_e6_comparison.png", dpi=150)
    plt.close(fig)
    print("Kaydedildi: e3_e6_comparison.png")


if __name__ == "__main__":
    plot_learning_curves()
    plot_e1_confusion_matrix()
    plot_comparison_bars()
