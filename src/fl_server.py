"""Aşama B/C/E: Flower koordinatör sunucusu.

--strategy fedavg  -> ödevin varsayılan toplulaştırması (E2-E5)
--strategy median  -> savunma yöntemi: coordinate-wise medyan (E6)
--ca-cert/--server-cert/--server-key verilirse TLS ile çalışır (Aşama C),
hiçbiri verilmezse şifresiz çalışır (sadece E2'nin izole karşılaştırması için).
"""
import argparse
from pathlib import Path
from typing import Optional

import flwr as fl
from flwr.common import FitRes, Parameters, Scalar, ndarrays_to_parameters, parameters_to_ndarrays
from flwr.server.client_proxy import ClientProxy

from src.defense import coordinate_median_aggregate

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


def build_strategy(name: str, num_clients: int):
    common_kwargs = dict(
        fraction_fit=1.0,
        fraction_evaluate=1.0,
        min_fit_clients=num_clients,
        min_evaluate_clients=num_clients,
        min_available_clients=num_clients,
    )
    if name == "fedavg":
        return fl.server.strategy.FedAvg(**common_kwargs)
    if name == "median":
        return MedianStrategy(**common_kwargs)
    raise ValueError(f"Bilinmeyen strateji: {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--server-address", default="0.0.0.0:8080")
    parser.add_argument("--num-rounds", type=int, default=None, help="verilmezse configs/common_config.yaml'daki num_rounds kullanılır")
    parser.add_argument("--num-clients", type=int, default=4)
    parser.add_argument("--strategy", choices=["fedavg", "median"], default="fedavg")
    parser.add_argument("--ca-cert", default=None)
    parser.add_argument("--server-cert", default=None)
    parser.add_argument("--server-key", default=None)
    args = parser.parse_args()

    if args.num_rounds is None:
        import yaml

        with open(ROOT / "configs" / "common_config.yaml", encoding="utf-8") as f:
            args.num_rounds = yaml.safe_load(f)["training"]["num_rounds"]

    certificates = None
    if args.ca_cert and args.server_cert and args.server_key:
        certificates = (
            Path(args.ca_cert).read_bytes(),
            Path(args.server_cert).read_bytes(),
            Path(args.server_key).read_bytes(),
        )

    strategy = build_strategy(args.strategy, args.num_clients)

    fl.server.start_server(
        server_address=args.server_address,
        config=fl.server.ServerConfig(num_rounds=args.num_rounds),
        strategy=strategy,
        certificates=certificates,
    )
