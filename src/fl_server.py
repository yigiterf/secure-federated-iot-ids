"""Aşama B/C/E: Flower koordinatör sunucusu.

Ödevin istediği gibi değerlendirme MERKEZİ yapılır: istemcilerin kendi yerel
evaluate() sonuçlarına değil, sunucunun elindeki val.csv (her tur) ve test.csv
(son tur) üzerindeki merkezi ölçümlere güveniyoruz (evaluate_fn).

--strategy fedavg  -> ödevin varsayılan toplulaştırması (E2-E5)
--strategy median  -> savunma yöntemi: coordinate-wise medyan (E6)
TLS sertifikaları verilirse şifreli, verilmezse şifresiz çalışır.
"""
import argparse
import json
from pathlib import Path
from typing import Optional

import flwr as fl
import torch
from flwr.common import FitRes, Parameters, Scalar, ndarrays_to_parameters, parameters_to_ndarrays
from flwr.server.client_proxy import ClientProxy

from src.data_prep import load_official_config, load_split, verify_integrity
from src.defense import coordinate_median_aggregate
from src.fl_common import set_model_parameters
from src.metrics import evaluate_classification
from src.model import AttackDetectorMLP

ROOT = Path(__file__).resolve().parent.parent


class MedianStrategy(fl.server.strategy.FedAvg):
    """FedAvg'nin ağırlıklı-ortalama birleştirmesi yerine coordinate-wise medyan kullanır."""

    def aggregate_fit(
        self,
        server_round: int,
        results: list[tuple[ClientProxy, FitRes]],
        failures: list,
    ) -> tuple[Optional[Parameters], dict[str, Scalar]]:
        if not results:
            return None, {}

        client_weights = [parameters_to_ndarrays(fit_res.parameters) for _, fit_res in results]
        aggregated = coordinate_median_aggregate(client_weights)
        return ndarrays_to_parameters(aggregated), {}


def make_evaluate_fn(cfg: dict, num_rounds: int, results_path: Optional[Path]):
    n_features = cfg["preprocessing"]["input_dim"]
    X_val, y_val, _ = load_split("val", cfg)
    X_test, y_test, _ = load_split("test", cfg)
    X_val_t, y_val_t = torch.tensor(X_val), torch.tensor(y_val)
    X_test_t, y_test_t = torch.tensor(X_test), torch.tensor(y_test)
    model = AttackDetectorMLP(input_dim=n_features)

    def evaluate_fn(server_round: int, parameters, config):
        set_model_parameters(model, parameters)
        val_metrics = evaluate_classification(model, X_val_t, y_val_t)
        print(
            f"[ROUND {server_round}] val: loss={val_metrics['loss']:.4f} "
            f"acc={val_metrics['accuracy']:.4f} attack_recall={val_metrics['attack_recall']:.4f} "
            f"fpr={val_metrics['fpr']:.4f}"
        )
        out_metrics = {f"val_{k}": v for k, v in val_metrics.items() if k != "confusion_matrix"}

        if server_round == num_rounds:
            test_metrics = evaluate_classification(model, X_test_t, y_test_t)
            print("=== NİHAİ TEST SONUÇLARI ===")
            for k, v in test_metrics.items():
                print(f"  {k}: {v}")
            out_metrics.update({f"test_{k}": v for k, v in test_metrics.items() if k != "confusion_matrix"})
            out_metrics["test_confusion_matrix"] = test_metrics["confusion_matrix"]

            if results_path is not None:
                results_path.parent.mkdir(parents=True, exist_ok=True)
                with open(results_path, "w", encoding="utf-8") as f:
                    json.dump(
                        {"val_metrics_last_round": val_metrics, "test_metrics": test_metrics},
                        f, indent=2, ensure_ascii=False,
                    )
                print(f"Sonuçlar kaydedildi: {results_path}")

        return val_metrics["loss"], out_metrics

    return evaluate_fn


def build_strategy(name: str, num_clients: int, evaluate_fn):
    common_kwargs = dict(
        fraction_fit=1.0,
        fraction_evaluate=0.0,  # istemci-taraflı evaluate kullanılmıyor, merkezi evaluate_fn yeterli
        min_fit_clients=num_clients,
        min_available_clients=num_clients,
        evaluate_fn=evaluate_fn,
    )
    if name == "fedavg":
        return fl.server.strategy.FedAvg(**common_kwargs)
    if name == "median":
        return MedianStrategy(**common_kwargs)
    raise ValueError(f"Bilinmeyen strateji: {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--server-address", default="0.0.0.0:8080")
    parser.add_argument("--num-rounds", type=int, default=None, help="verilmezse ortak_yapilandirma.json'daki num_rounds kullanılır")
    parser.add_argument("--num-clients", type=int, default=4)
    parser.add_argument("--strategy", choices=["fedavg", "median"], default="fedavg")
    parser.add_argument("--ca-cert", default=None)
    parser.add_argument("--server-cert", default=None)
    parser.add_argument("--server-key", default=None)
    parser.add_argument("--results-path", default=None, help="Nihai val/test metriklerinin kaydedileceği JSON dosyası")
    parser.add_argument("--auth-port", type=int, default=None, help="Verilirse, gerçek istemciler Flower'a bağlanmadan önce bu TCP portunda imzalı kimlik doğrulamasından geçmek zorunda kalır (Aşama C2)")
    parser.add_argument("--auth-registry", default="configs/authorized_clients.json")
    args = parser.parse_args()

    cfg = load_official_config()
    verify_integrity(cfg)
    num_rounds = args.num_rounds or cfg["federated"]["num_rounds"]

    if args.auth_port is not None:
        from src.auth.network_auth import start_auth_server_background

        auth_host = args.server_address.split(":")[0] or "0.0.0.0"
        start_auth_server_background(auth_host, args.auth_port, args.auth_registry, str(ROOT))
        print(f"İstemci kimlik doğrulama kapısı açık: {auth_host}:{args.auth_port}")

    certificates = None
    if args.ca_cert and args.server_cert and args.server_key:
        certificates = (
            Path(args.ca_cert).read_bytes(),
            Path(args.server_cert).read_bytes(),
            Path(args.server_key).read_bytes(),
        )

    results_path = ROOT / args.results_path if args.results_path else None
    evaluate_fn = make_evaluate_fn(cfg, num_rounds, results_path)
    strategy = build_strategy(args.strategy, args.num_clients, evaluate_fn)

    fl.server.start_server(
        server_address=args.server_address,
        config=fl.server.ServerConfig(num_rounds=num_rounds),
        strategy=strategy,
        certificates=certificates,
    )
