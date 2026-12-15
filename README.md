# Monte Carlo Estimation of $\pi$ on a 6-Node MPI & Ray Cluster

**3.96× faster at $10^8$ samples on 8 MPI workers (3.69× across all 6 nodes, and 3.19× on Ray), verified bit-identical against a single-process Serial Oracle.**

---

## 1. Team

- **Course:** SCx61 Distributed Computing — Faculty of Computers and Artificial Intelligence (BFCAI), Benha University, Fall 2026
- **Members:**
  - **Moaaz Sherif** (`@moaazzsherif`) — Architecture, Failure Analysis & Cloud Deployment
  - **Abdelrahman Mahmoud** (`@Abdelrahman31-dot`) — Monte Carlo Math, Deterministic RNG & Serial Oracle
  - **Moaaz Mohamed** (`@Moaazmohamed123`) — MPI Parallelization (`MPI.Reduce`, `Barrier`, `Wtime`) & Correctness Verification
  - **Makram Mohamed** — Docker 6-Node Cluster, SSH Networking & `hostfile`
  - **Mostafa Akram** (`@MostafaAkram20`) — Scaling Benchmarks, Speedup/Efficiency & Visualization

---

## 2. Demo

- **Demo Video (3–5 min):** [Watch Demo Video on Google Drive](https://drive.google.com/file/d/1ZRXKLgXlLvEV3RNmDbsVrAXJmclJ8IYf/view)
- **Interactive Finora SaaS Console (Local):** [Launch at http://localhost:18080](http://localhost:18080) *(start cluster first via `bash run.sh up && bash run.sh web`)*
- **Interactive Finora SaaS Console (Cloud / 1-Click):** [![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/moaazzsherif/mpi-monte-carlo-pi?quickstart=1) *(then run `docker compose up -d --wait && bash run.sh web` and open forwarded port `18080`)*
- **LinkedIn Post:** *(Link to be added by Sat 26/12/2026)*

![Cloud Benchmark Execution](docs/screenshots/03_codespaces_benchmark_results.png)

---

## 3. The Problem

Monte Carlo integration is widely used in scientific computing, physics, and financial modeling to estimate quantities that are expensive or impossible to compute analytically. Achieving low statistical error requires tens or hundreds of millions of independent random trials ($N \ge 10^8$), which bottlenecks on a single CPU core when executed sequentially. Because each sample is independent, splitting the trial space across distributed workers should reduce wall-clock runtime—provided we avoid duplicate random streams and minimize synchronization overhead.

---

## 4. Architecture

![System Architecture](docs/architecture.png)

```mermaid
flowchart TD
  subgraph Docker Host
    subgraph clusternet: Bridge Network
      subgraph node0
        R0[Rank 0: Master / Worker]
        R1[Rank 1: Worker]
      end
      subgraph node1
        R2[Rank 2: Worker]
        R3[Rank 3: Worker]
      end
      subgraph node2
        R4[Rank 4: Worker]
        R5[Rank 5: Worker]
      end
      subgraph node3
        R6[Rank 6: Worker]
        R7[Rank 7: Worker]
      end
      subgraph node4
        R8[Rank 8: Worker]
        R9[Rank 9: Worker]
      end
      subgraph node5
        R10[Rank 10: Worker]
        R11[Rank 11: Worker]
      end
    end
  end

  R1 & R2 & R3 & R4 & R5 & R6 & R7 & R8 & R9 & R10 & R11 -->|MPI.Reduce SUM int64| R0
```

- **Cluster Nodes:** Six Debian Bookworm Docker containers (`node0` through `node5`) connected over a user-defined bridge network (`clusternet`) with embedded DNS and passwordless Ed25519 SSH (`Host node*`).
- **Process Placement (`src/distributed/hostfile`):** `2 slots` per node (`12` MPI slots total across `6` nodes), using `--map-by node` to spread ranks evenly across all containers sharing the repository via bind mount (`.:/home/student/project`).
- **Serial Baseline (`src/serial/pi_serial.py`):** Runs all `200` deterministic blocks (`500,000` points each) sequentially on `1` process.
- **MPI Distributed (`src/distributed/pi_mpi.py`):** Distributes blocks round-robin (`blocks[rank::size]`), synchronizes via `comm.Barrier()`, and aggregates `local_inside` (`np.int64`) to `Rank 0` using `comm.Reduce(..., op=MPI.SUM, root=0)`.
- **Ray Extension (`src/distributed/pi_ray.py`):** Dispatches the same deterministic block batches to `@ray.remote` worker tasks and gathers counts via `ray.get()`.

---

## 5. Quick Start

```bash
git clone https://github.com/moaazzsherif/mpi-monte-carlo-pi.git && cd mpi-monte-carlo-pi
docker compose up -d --build --wait
bash run.sh test
bash run.sh run
bash run.sh bench
bash run.sh web    # Interactive Ask-the-Cluster Console at http://localhost:18080
docker compose down
```

---

## 6. Results

Measured on **100,000,000 points** (`200` blocks × `500,000`, `seed=42`, **median** of 3 trials per configuration; Oracle `inside = 78,540,442`, $\pi = 3.141617680000$, $|\text{err}| = 2.503 \times 10^{-5}$):

| Framework | Workers | Median Time (s) | Min Time (s) | Speedup | Efficiency (%) | Oracle |
|---|---:|---:|---:|---:|---:|---|
| Serial | 1 | 1.7716 | 1.7245 | 1.00x | 100.0% | ORACLE |
| MPI | 1 | 1.7487 | 1.6979 | 1.01x | 101.3% | PASS |
| MPI | 2 | 0.9404 | 0.9241 | 1.88x | 94.2% | PASS |
| MPI | 4 | 0.6023 | 0.5769 | 2.94x | 73.5% | PASS |
| MPI | 6 | 0.4804 | 0.4702 | 3.69x | 61.5% | PASS |
| MPI | 8 | 0.4472 | 0.4333 | 3.96x | 49.5% | PASS |
| MPI | 12 | 0.4564 | 0.4335 | 3.88x | 32.3% | PASS |
| Ray | 1 | 1.9371 | 1.7979 | 0.91x | 91.5% | PASS |
| Ray | 2 | 1.1654 | 1.1368 | 1.52x | 76.0% | PASS |
| Ray | 4 | 0.7375 | 0.7074 | 2.40x | 60.1% | PASS |
| Ray | 6 | 0.5669 | 0.5597 | 3.12x | 52.1% | PASS |
| Ray | 8 | 0.5553 | 0.5519 | 3.19x | 39.9% | PASS |
| Ray | 12 | 0.6259 | 0.6168 | 2.83x | 23.6% | PASS |

![Speedup Chart](docs/speedup.png)

### Cloud Execution (GitHub Codespaces · Azure `6.8.0-1070-azure` · 2 vCPUs)
Executed remotely via `bash cloud_run.sh` (`100,000,000` points, 3 trials/config): `Serial = 2.2886s`, `MPI n=2 = 1.9662s (1.16x speedup)`, plateauing at `n=3..6` (`0.89x–1.04x`) due to the 2-vCPU hardware ceiling. All runs passed the Oracle check.

---

## 7. Correctness

To prove mathematical equivalence between Serial, MPI, and Ray regardless of worker count:
- Every block `b` is seeded deterministically via `np.random.SeedSequence([seed, b])` in `src/serial/mc_common.py`.
- `tests/test_correctness.py` executes `pi_serial.py`, `pi_mpi.py` (`n=6` across all 6 nodes), and `pi_ray.py` (`workers=6`) on the same input and seed, asserting exact equality on `total_inside` and `estimated_pi` and printing `PASS` (`inside_diff=0`, `|pi_diff|=0.000e+00`).

---

## 8. What Broke and How We Fixed It

Our initial naive MPI implementation (`src/distributed/pi_mpi_buggy.py`) exited with code `0` on healthy containers yet failed Oracle verification (`inside_diff=694`). Per-rank `--tag-output` logs proved all 6 ranks used the same `seed=42` (`13,089,958` identical hits each) and floor division `points // size` dropped 4 remainder points. Switching to block-level `SeedSequence([seed, block_id])` and `blocks[rank::size]` resolved both issues (`PASS`).

See the full evidence trail in [docs/FAILURE_LOG.md](docs/FAILURE_LOG.md).

---

## 9. Our Extension, Limitations & Next Steps

### Our Extension 1 — Applied Finance: Parallel European Call Option Pricing (`MPI` vs. Black–Scholes)
To solve a real banking cut-off problem (pricing thousands of options daily), we applied the exact same deterministic block sampling + `MPI.Reduce` pattern (`src/serial/option_serial.py`, `src/distributed/option_mpi.py`) to price **European Call Options** ($S_0=100, K=105, r=5\%, \sigma=20\%, T=1$) under Geometric Brownian Motion:
- **Accuracy vs. Analytical Black–Scholes (@ 20M paths):**
  - Exact Black–Scholes price: **`8.021352`**
  - Distributed MPI Monte Carlo price: **`8.024409`** (`95% CI = [8.018625, 8.030193]`, **`in_95_CI = True`**)
- **Portfolio Throughput (`50 options × 1,000,000 paths`, median of 3 trials):**

| MPI Ranks | Median Time (s) | Options / sec | Speedup | Efficiency (%) |
|---:|---:|---:|---:|---:|
| 1 | 1.4341 | 34.86 | 1.00x | 100.0% |
| 2 | 0.9502 | 52.62 | 1.51x | 75.5% |
| 4 | 0.5669 | 88.19 | 2.53x | 63.2% |
| 6 | 0.5121 | 97.64 | 2.80x | 46.7% |
| 8 | 0.5118 | 97.70 | 2.80x | 35.0% |
| 12 | 0.6851 | 72.98 | 2.09x | 17.4% |

![Option Throughput](docs/option_throughput.png)

### Our Extension 2 — MPI vs. Ray on $\pi$ Estimation
We also implemented the exact same 100M-point $\pi$ workload in **Ray** (`src/distributed/pi_ray.py`). Across `6` to `8` workers, MPI (`0.4804s`/`3.69x` at `n=6`, peaking at `0.4472s`/`3.96x` at `n=8`) consistently outperformed Ray (`0.5669s`/`3.12x` at `n=6`, `0.5553s`/`3.19x` at `n=8`) because MPI uses direct C-level collective `Reduce` across pre-spawned ranks, whereas Ray incurs Python task-scheduling and Plasma object-store overhead.

### Our Extension 3 — **Finora** Distributed Risk & Option Valuation SaaS (`src/web/`)
A full-featured, zero-dependency SaaS web platform (`bash run.sh web` → `http://localhost:18080`) solving real-world bank market cut-off deadlines and retail stock risk simulation on top of our 6-node cluster:
- **Auth & Cluster-Backed Plans (`src/web/auth_store.py`):** SQLite-persisted accounts (`Starter`: `1` rank, `Pro`: `6` nodes, `Enterprise`: `12` slots + Ray), 1-click Demo login (`demo@finora.ai`), live plan switching, and run history/quota tracking.
- **Distributed Risk MPI Engine (`src/web/risk_mpi.py`):** Computes Option Fair Price (`95% CI` vs. Black–Scholes), profit probability `P(S_T >= target)`, empirical `VaR 95%` risk floor, and a 40-bin `MPI.Reduce` terminal price histogram across `node0..node5`.
- **Bank Cut-Off Stress Test & Committee Mode:** Live `1 Rank` vs. `6–12 Ranks` market-close SLA comparison, bilingual EN/AR Advisor chat, 60fps animated network backdrop, live 6-node topology SVG, and side-by-side Bug Lab (`pi_mpi_buggy.py` vs. `pi_mpi.py`).

- **Limitations:** On a single Docker host, adding containers (`node0..node5`) exposes `12` MPI slots but shares physical CPU cores—so $\pi$ efficiency drops from `94.2%` (`n=2`) to `32.3%` (`n=12`), and Option throughput peaks at `~97.7 options/sec` (`n=6..8`) before dropping to `72.98 options/sec` at `n=12` due to CPU contention and 50 consecutive `MPI.Reduce` barriers.
- **Next Steps:** Batch multiple options per `Reduce` call (vectorized 2D reduction) and deploy across separate physical Cloud VMs to scale beyond 4–6 cores.

---

## 10. Tech Stack & Versions

- **Python:** `3.11.2`
- **Containerization:** Docker & Docker Compose (`debian:bookworm-slim`)
- **MPI Stack:** Open MPI `4.1.4`, `mpi4py==3.1.4`
- **Ray Extension:** `ray==2.40.0`
- **Numerical & Plotting:** `numpy==1.24.2`, `matplotlib==3.6.3`

---

## 11. Acknowledgements

- **Course:** SCx61 Distributed Computing, Faculty of Computers and Artificial Intelligence, Benha University
- **Instructor / TA:** Eng. Norhan Saber (cluster scaffolding & course engineering loop)
- **Data:** Synthetic uniform random points generated deterministically via NumPy `SeedSequence` (see [data/README.md](data/README.md)).
