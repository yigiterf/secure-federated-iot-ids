# How this project works (English overview)

This is a plain-English explainer of the whole project: what problem it solves, how the pieces fit together, and how to run it. It assumes no prior knowledge of TLS or federated learning.

## 1. The problem this project solves

Imagine 4 hospitals. Each wants a machine-learning model that tells "attack traffic" apart from "normal traffic" on its own network. None of them wants to share its raw network data with anyone else — not with the other hospitals, not with a central server.

**Question:** how do you train *one shared* model that benefits from all 4 hospitals' experience, without any of them ever sharing their raw data?

**Answer — Federated Learning:**
1. Each hospital ("client") trains the model on its *own* data, on its *own* machine.
2. The hospital sends only the *numbers the model learned* (its weights) to a coordinator server — never the raw data.
3. The server combines the 4 hospitals' numbers (e.g. by averaging — this is called **FedAvg**) into a new shared model, and sends it back.
4. This repeats for several "rounds" until the model is good.

In this project, the 4 "clients" aren't real hospitals — they're 4 separate programs (processes) on the same machine, each working on its own slice of a real IoT attack-traffic dataset (**CICIoT2023**).

This is a "Computer Security" course assignment because federated learning, while itself a privacy *solution*, raises new security questions:
- Can someone eavesdrop on the client-server conversation (the model weights)? → solved with **TLS** (encryption).
- Can a fake party pretend to be a hospital and join? → solved with **client authentication**.
- Can an *authorized* hospital act in bad faith and corrupt the shared model? → the **poisoning attack**, and a **defense** against it.

## 2. System architecture

```
        ┌──────────────────────────┐
        │     Coordinator server   │  (the Flower server)
        │  - FedAvg / median       │
        │  - holds val.csv/test.csv│  (ONLY here, never sent to clients)
        │  - TLS certificate       │
        └─────────────┬────────────┘
           TLS 1.2/1.3 │ (4 separate connections)
     ┌────────┬────────┼────────┬────────┐
  Client1  Client2  Client3  Client4
  (its own slice of train.csv, separate processes)
```

- **Model:** a small MLP (multi-layer perceptron), input size 39 (number of network-traffic features), two hidden layers (64 and 32 neurons, ReLU activation), one output number ("attack probability").
- **Framework:** [Flower](https://flower.ai/) (`flwr==1.44.0`), using `flwr.client.NumPyClient` and `flwr.server.strategy.FedAvg`.
- **TLS:** a self-signed Certificate Authority (`certs/ca.pem`) plus a server certificate (`certs/server.pem`), TLS 1.2/1.3.
- **Authentication:** each client has its own Ed25519 key pair; the server only accepts the 4 registered clients, verified via a signed challenge-response handshake over a real TCP socket.

## 3. The dataset

- **Source:** [CICIoT2023](https://www.unb.ca/cic/datasets/iotdataset-2023.html), a real IoT network-attack dataset.
- **Size:** a shared sample of 50,000 records (25,000 benign / 25,000 attack), seed 42, provided by the course as `FL_TLS_Ortak_Veri_v1`.
- **Split:** stratified 80/10/10 (train 40,000 / val 5,000 / test 5,000), fixed and identical across every experiment.
- **Preprocessing:** 39 features, z-score standardization — the mean/scale values are **fixed** (computed once, from train only, by the instructor) and never recomputed by us.
- **Splitting across clients:** only `train.csv` (40,000 records) is divided among the 4 clients.
  - **IID:** equal share per client (5,000 benign + 5,000 attack each).
  - **Non-IID:** unequal benign ratios per client (20% / 40% / 60% / 80%), still 10,000 records each.

A `.csv` file is just a plain-text table — one line per record, values separated by commas, no special software required to read it. That's why it's used everywhere for this kind of tabular data.

## 4. What a "weight" actually is

The model's "knowledge" lives entirely in a set of plain numbers called **weights**. A single layer like `nn.Linear(39, 64)` is really just a 39×64 grid of numbers (plus 64 bias numbers) that the input gets multiplied against. The whole model (39→64→32→1) has roughly **4,700 such numbers**, all randomly initialized at the start.

**Training** repeatedly nudges these ~4,700 numbers in a direction that reduces prediction error (the "loss"), using an optimizer called **Adam**. After enough nudging, the numbers encode "how to tell attack traffic from normal traffic".

**This is exactly what gets shared in federated learning:** a client never sends its raw traffic logs — it sends this list of ~4,700 numbers (via `get_model_parameters`/`set_model_parameters` in `src/fl_common.py`). The server combines 4 clients' number-lists (average or median) into one.

## 5. What TLS actually is

Without protection, network traffic between two computers is readable by anyone who can intercept it — like a postcard. **TLS (Transport Layer Security)** locks that traffic in an envelope only the intended recipient can open: the two sides agree on a secret key (the "handshake"), then everything is encrypted with it.

To know you're really talking to the right server (not an impostor), TLS uses **certificates** — a kind of ID card, normally signed by a trusted authority (a CA). In this lab setting, we are our own CA (`scripts/generate_tls_certs.sh`): we generate our own CA key, self-sign it, then use it to sign the server's certificate.

**Proof, captured with Wireshark/tshark:**
- In plaintext mode, the gRPC service name (`/flwr.proto.FlowerService/Join`) is directly visible in the raw bytes.
- In TLS mode, every packet after the handshake is labeled "Application Data" — opaque ciphertext.
- Connecting with a certificate signed by the wrong CA is rejected outright (`CERTIFICATE_VERIFY_FAILED`).

## 6. Client authentication (who are you, really?)

TLS proves the traffic can't be read or tampered with — it does *not* prove the party on the other end is one of our 4 registered clients. For that, each client gets an **Ed25519** key pair (a private key only it holds, a public key the server keeps on file). When a client connects:

1. It tells the server its claimed identity (e.g. `client_1`).
2. The server sends back a random challenge (a one-time random string).
3. The client signs that challenge with its *private* key and sends the signature back.
4. The server verifies the signature against `client_1`'s registered *public* key.
5. Only if (a) the client ID is registered, (b) it isn't revoked, and (c) the signature checks out, does the server say `ALLOWED` — and only then does the client even attempt the real Flower connection.

This was tested with 4 positive cases (the real clients) and 3 negative cases (an unregistered 5th client, a client signing with the *wrong* key, and a revoked client) — all behave as expected, over a real TCP socket.

## 7. The poisoning attack — and why it barely worked

An *authorized* client (always `client_1` in our experiments) can still act in bad faith: before training, it relabels a chosen fraction (30% / 60% / 100%) of its own "Attack" records as "Normal" (`src/poisoning.py`). TLS and authentication can't stop this — they verify *who* is talking and that the channel is private, not whether the data they're training on is honest.

**Surprising result:** with 4 equally-weighted clients under plain FedAvg, even a 100% flip rate on one client only dropped Attack Recall by about 0.0013 (from 0.9816 to 0.9803) — barely measurable. The reason: FedAvg averages all 4 clients' updates, and the 3 honest clients' correct signal dominates a single bad client's contribution. The defense (see below) erases even that tiny remaining effect.

## 8. The defense — coordinate-wise median

Instead of averaging the 4 clients' weight updates (`fedavg_aggregate`), the defense strategy takes the **median** (middle value) at each position (`coordinate_median_aggregate` in `src/defense.py`). Analogy: if 4 friends' exam scores are 85, 88, 90, and one nonsense score of 0, the *average* (65.75) is dragged way down by the nonsense score, but the *median* (≈86.5) barely moves — it only looks at the "middle" value, ignoring extreme outliers. The same logic protects the shared model from one poisoned client's extreme update.

## 9. How a round actually runs (the execution trace)

```
1. (one-time setup) generate_tls_certs.sh, generate_client_keys.sh
      → produce certs/, keys/

2. Server starts (src/fl_server.py):
     load_official_config() + verify_integrity()   [src/data_prep.py]
     make_evaluate_fn()  → loads val.csv + test.csv (server-only!)
     build_strategy()    → FedAvg or MedianStrategy
     flwr.server.start_server()  → starts listening (TLS if certs given)

3. Each of 4 clients starts (src/fl_client.py), as separate OS processes:
     load_official_config()
     (optional) authenticate_over_network()  → auth gate, before Flower at all
     AttackDetectorClient.__init__()
       → AttackDetectorMLP (the model)
       → load_client_data(): partition_iid/non_iid, then (if client_1 + poisoned)
         flip_attack_labels_to_benign()
     flwr.client.start_numpy_client()  → connects to server (TLS handshake here)

4. For 10 rounds, Flower itself drives the loop, calling OUR functions:
     client:  fit()            → 1 local epoch of training, returns new weights
     server:  aggregate_fit()  → fedavg_aggregate() or coordinate_median_aggregate()
     server:  evaluate_fn()    → evaluate_classification() scores the new model on val.csv

5. On the final round, evaluate_fn() ALSO scores on test.csv and saves the
   result to results/experiments/<name>.json.
```

Once all 25 experiment runs (E2–E6, repeated over 3 seeds / 3 poison ratios where required) are done, `scripts/aggregate_results.py` groups them and computes mean±std, `scripts/make_plots.py` draws the figures, and `scripts/build_report_pdf.py` turns the Markdown report into a PDF.

## 10. Results summary

| Experiment | Setup | Accuracy | Attack Recall | FPR |
|---|---|---:|---:|---:|
| E1 | Centralized (single machine) | 0.9902 | 0.9820 | 0.0016 |
| E2 | Federated, IID, plaintext | 0.9904 | 0.9816 | 0.0008 |
| E3 | Federated, IID, TLS (3 seeds) | 0.9901 ± 0.0004 | 0.9816 ± 0.0000 | 0.0013 ± 0.0008 |
| E4 | Federated, Non-IID, TLS (3 seeds) | 0.9903 ± 0.0001 | 0.9816 ± 0.0000 | 0.0011 ± 0.0002 |
| E5 | Poisoned, 30/60/100% (no defense) | ~0.990 | 0.9803–0.9813 | ~0.0000–0.0004 |
| E6 | Poisoned + median defense | ~0.990 | 0.9816 (fully recovered) | ~0.0007–0.0011 |

## 11. Running it yourself

```bash
# one-time setup
./scripts/generate_tls_certs.sh
./scripts/generate_client_keys.sh

# authentication tests (4 positive + 3 negative)
python scripts/test_auth.py
python scripts/test_network_auth.py

# centralized baseline (Stage A / E1)
python -m src.centralized_train

# full federated system, real processes, TLS on
./scripts/test_fl_local.sh --tls

# wrong-certificate rejection proof
./scripts/test_tls_rejection.sh

# packet capture (plaintext vs TLS)
./scripts/capture_traffic.sh plaintext
./scripts/capture_traffic.sh tls

# the full 25-run experiment matrix, then summarize + plot + build the PDF report
python scripts/run_experiment.py matrix --resume
python scripts/aggregate_results.py
python scripts/make_plots.py
python scripts/build_report_pdf.py
```

See [`task_assignment.md`](task_assignment.md) in this folder for how the 3 team members split up ownership of these files.
