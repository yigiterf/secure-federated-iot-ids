# Task Assignment — 3-Person Group Work

This project is split between 3 people into **logically self-contained** parts, following the assignment's own stage structure (A, B/C, C2, D, E). Everyone studies their own part in depth, but since the oral defense may touch on the overall flow too, there is a shared foundation everyone reads first.

**Workload balance (measured by actual lines of code, via `wc -l`):** Person 1 — 633 lines, Person 2 — 679 lines, Person 3 — 640 lines (out of 1952 total, at most ~7% difference; re-measured after the scripts added while completing the report's missing outputs). In the first draft of this split, Person 3 (the federated system + attack/defense + the *entire* experiment orchestration) carried almost 3x Person 1's load; `aggregate_results.py`, `make_plots.py`, and `build_report_pdf.py` (results analysis/reporting — closer to Person 1's "data" theme) were moved from Person 3 to Person 1 to balance it out.

## Shared foundation (everyone reads this first)

Before jumping into your own part, all 3 people should read:

1. `00_proje_ozeti_ve_terimler.md` — what the project is, why it exists, a glossary of core terms (federated learning, TLS, FedAvg, IID/Non-IID, label flipping). (Turkish; ask a teammate or use this folder's README for the English big picture.)
2. `10_sifirdan_ogrenme_rehberi.md` — a file-by-file, execution-order walkthrough of the whole project (7 "stops"). This is the single most important reference for the oral defense.
3. This folder's own [`README.md`](README.md) — an English explainer of how the whole project works, for quick reference.

Once you've read these, move to your own section below.

---

## 👤 Person 1 — Data, the Centralized Model, and Results Analysis (Stage A + reporting)

**What you'll learn:** Where the dataset comes from, how it's prepared/split, how the "non-federated" baseline model (E1) is trained, and how the raw results from all 25 experiments get turned into tables, figures, and a PDF.

### Files you own
| File | What it does |
|---|---|
| `src/model.py` | The neural network architecture (39→64→32→1 MLP) |
| `src/data_prep.py` | Data loading, integrity check, scaling, client partitioning (IID/Non-IID) |
| `src/metrics.py` | Accuracy/Precision/Attack Recall/F1/FPR computation |
| `src/centralized_train.py` | Stage A: centralized (single-machine) training — the E1 experiment's code |
| `scripts/aggregate_results.py` | Collects the 25 experiment result JSONs into a mean±std summary table |
| `scripts/make_plots.py` | Generates figures from logs and result files (including per-experiment confusion matrices and learning curves) |
| `scripts/build_report_pdf.py` | Converts the Markdown report into a PDF |
| `data/FL_TLS_Ortak_Veri_v1/` | The real dataset package the instructor provided (README, official config, train/val/test CSVs) |

### Concepts you need to know
CSV format, train/val/test split, z-score scaling (and why it's not recomputed), the concept of a "weight", epoch/batch/loss/optimizer, Adam, BCEWithLogitsLoss, what Accuracy/Precision/Recall/F1/FPR mean, the confusion matrix, IID vs Non-IID partitioning.

### You should be able to explain
- Where the dataset comes from (CICIoT2023) and the structure of the instructor's shared sample (50,000 records, 80/10/10 split).
- Exactly what `partition_iid`/`partition_non_iid` do, and why they guarantee no overlap and full usage of all 40,000 training records.
- Why E1 (the centralized model) exists at all — it's the baseline every federated experiment is compared against.
- The E1 result: Accuracy 0.9902, Attack Recall 0.9820, FPR 0.0016.

### Commands you can demo live
```bash
python -m src.centralized_train
python scripts/aggregate_results.py
python scripts/make_plots.py
```

---

## 👤 Person 2 — Network Security: TLS and Authentication (Stage C, C2)

**What you'll learn:** How client-server communication is encrypted, how the server verifies client identities, and how both are proven with real network traffic.

### Files you own
| File | What it does |
|---|---|
| `scripts/generate_tls_certs.sh` | Generates the CA + server TLS certificate |
| `scripts/generate_client_keys.sh` | Generates an Ed25519 key pair for each of the 4 clients |
| `src/auth/sign_verify.py` | Signing / signature verification (wraps openssl) |
| `src/auth/server_auth.py` | Authorized-client registry + accept/reject decision |
| `src/auth/network_auth.py` | Runs authentication over a real TCP socket, before Flower connects |
| `scripts/test_auth.py` | 4 positive + 3 negative authentication tests (in-process) |
| `scripts/test_network_auth.py` | Same tests, over a real TCP socket |
| `scripts/test_tls_rejection.sh` | Proves a connection with the wrong certificate gets rejected |
| `scripts/capture_traffic.sh` | Captures plaintext vs TLS traffic with Wireshark/tshark (`ROUNDS=10` for full-length runs) |
| `scripts/test_auth_fl_clients.sh` | Runs the 3 negative auth scenarios with real `fl_server`/`fl_client` processes, producing client output + server logs |

### Concepts you need to know
Encryption / the TLS handshake, certificates and Certificate Authorities (CA), self-signed certificates, Ed25519 signing, challenge-response authentication, the difference between gRPC/HTTP2/Protobuf's "structural readability" and actual encryption, Wireshark/tshark packet analysis.

### You should be able to explain
- How the CA and server certificate were generated, and why we used our own self-signed CA.
- The full authentication handshake (send challenge → sign it → verify → ALLOWED/DENIED).
- Why each of the 3 negative test scenarios (unregistered client, wrong key, revoked client) gets rejected.
- The Wireshark evidence: in plaintext mode the gRPC service name is readable in raw bytes; in TLS mode everything is opaque "Application Data".
- Precisely what TLS protects against, and what it does *not* protect against (see Person 3's poisoning topic).

### Commands you can demo live
```bash
./scripts/generate_tls_certs.sh
./scripts/generate_client_keys.sh
python scripts/test_auth.py
python scripts/test_network_auth.py
./scripts/test_tls_rejection.sh
./scripts/test_auth_fl_clients.sh
./scripts/capture_traffic.sh tls
ROUNDS=10 ./scripts/capture_traffic.sh tls   # for data-volume measurement
```

---

## 👤 Person 3 — The Federated System, Attack/Defense, and Experiments (Stage B, D, E)

**What you'll learn:** How the 1 server + 4 clients actually come together at runtime, how one client can poison the shared model, how the defense works, and how the full experiment matrix is run and turned into a report.

### Files you own
| File | What it does |
|---|---|
| `src/fl_common.py` | PyTorch ↔ Flower format converter |
| `src/fl_server.py` | Coordinator server (FedAvg/median strategy, centralized evaluation) |
| `src/fl_client.py` | Client process (run as 4 separate copies) |
| `src/poisoning.py` | Label-flipping attack |
| `src/defense.py` | FedAvg and coordinate-wise median aggregation |
| `scripts/run_experiment.py` | Orchestrator that runs the full E2-E6 experiment matrix (25 runs) |
| `scripts/measure_network.py` | Network/operational measurements: sent/received data volume from the pcaps, run time from the logs, comparison with the theoretical model size |
| `results/` | All experiment outputs (result JSONs, logs) |

### Concepts you need to know
One federated round (fit → aggregate_fit → evaluate_fn loop), FedAvg vs coordinate-wise median, the label-flipping attack and why its effect gets "diluted", why centralized (server-side) evaluation is required, the idea of a separate OS process (subprocess), reproducibility via mean±std over multiple seeds.

### You should be able to explain
- The full lifecycle of one federated round: server says "train" → clients train 1 local epoch → weights are aggregated (FedAvg/median) → server scores the result on `val.csv`.
- Why poisoning (1 of 4 clients, even at a 100% flip rate) ends up having a very small effect (3 honest clients dominate the average/median).
- How the median defense differs from FedAvg and why it's more robust.
- How the 25 experiments (`run_experiment.py matrix`) are run automatically as separate processes (turning those result JSONs into tables/figures is Person 1's job — but you're the one producing them).
- The network/operational measurements: ≈770-790 KiB payload per direction over 10 rounds (within ~5% of the theoretical 4,673 params × 4 bytes = 18.3 KiB × number of transfers), TLS adds +1.6% to total traffic, FedAvg ≈ median run time (18.8 vs 17.3 s).

### Commands you can demo live
```bash
./scripts/test_fl_local.sh --tls
python scripts/run_experiment.py run --name demo --distribution iid --tls --seed 42
python scripts/measure_network.py
```

---

## Final note

The instructor may ask any one of you about another person's section too — so **everyone should at least know the overall flow in `10_sifirdan_ogrenme_rehberi.md`**, and go deep only in your own assigned part.
