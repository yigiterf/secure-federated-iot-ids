#!/usr/bin/env python3
"""results/experiments/*.json dosyalarını okuyup E3-E6 için tohumlar arası
ortalama±std hesaplar, E1/E2 için tek koşu sonucunu olduğu gibi alır.
Çıktı: results/summary.json ve results/summary.md (rapor için hazır tablo).
"""
import json
import re
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
EXP_DIR = ROOT / "results" / "experiments"
METRIC_KEYS = ["accuracy", "precision", "attack_recall", "f1", "fpr", "loss"]


def load_all():
    runs = {}
    for path in sorted(EXP_DIR.glob("*.json")):
        with open(path, encoding="utf-8") as f:
            runs[path.stem] = json.load(f)
    return runs


def group_by_experiment(runs: dict) -> dict:
    """E3_iid_tls_seed42 -> grup 'E3_iid_tls', E5_poison30_seed43 -> grup 'E5_poison30' ..."""
    groups = {}
    for name, data in runs.items():
        group = re.sub(r"_seed\d+$", "", name)
        groups.setdefault(group, []).append(data)
    return groups


def mean_std_table(groups: dict) -> dict:
    out = {}
    for group, runs in groups.items():
        n = len(runs)
        entry = {"n_seeds": n}
        for k in METRIC_KEYS:
            values = [r["test_metrics"][k] for r in runs if "test_metrics" in r]
            if values:
                entry[f"{k}_mean"] = float(np.mean(values))
                entry[f"{k}_std"] = float(np.std(values))
        out[group] = entry
    return out


def write_markdown(summary: dict, path: Path):
    lines = ["# Deney Sonuçları Özeti (test kümesi, ortalama ± std)\n"]
    lines.append("| Deney | n(tohum) | Accuracy | Precision | Attack Recall | F1 | FPR |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for group in sorted(summary.keys()):
        e = summary[group]
        def fmt(k):
            if f"{k}_mean" not in e:
                return "-"
            if e["n_seeds"] > 1:
                return f"{e[f'{k}_mean']:.4f} ± {e[f'{k}_std']:.4f}"
            return f"{e[f'{k}_mean']:.4f}"
        lines.append(f"| {group} | {e['n_seeds']} | {fmt('accuracy')} | {fmt('precision')} | "
                      f"{fmt('attack_recall')} | {fmt('f1')} | {fmt('fpr')} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    runs = load_all()
    print(f"{len(runs)} koşu bulundu: {sorted(runs.keys())}")

    groups = group_by_experiment(runs)
    summary = mean_std_table(groups)

    out_json = ROOT / "results" / "summary.json"
    out_md = ROOT / "results" / "summary.md"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    write_markdown(summary, out_md)

    print(f"\nKaydedildi: {out_json}")
    print(f"Kaydedildi: {out_md}")
    print()
    print(out_md.read_text(encoding="utf-8"))
