# Monte Carlo Estimation of $\pi$ on a 3-Node MPI & Ray Cluster

**3.51× faster at $10^8$ samples on 6 MPI workers (and 2.81× on Ray), verified bit-identical against a single-process Serial Oracle.**

---

## 1. Team

- **Course:** SCx61 Distributed Computing — Faculty of Computers and Artificial Intelligence (BFCAI), Benha University, Fall 2026
- **Members:**
  - **Moaaz Sherif** (`@moaazzsherif`) — Architecture, Failure Analysis & Cloud Deployment
  - **Abdelrahman Mahmoud** (`@Abdelrahman31-dot`) — Monte Carlo Math, Deterministic RNG & Serial Oracle
  - **Moaaz Mohamed** (`@Moaazmohamed123`) — MPI Parallelization (`MPI.Reduce`, `Barrier`, `Wtime`) & Correctness Verification
  - **Makram Mohamed** — Docker 3-Node Cluster, SSH Networking & `hostfile`
  - **Mostafa Akram** (`@MostafaAkram20`) — Scaling Benchmarks, Speedup/Efficiency & Visualization

---

## 2. Demo

- **Demo Video (3–5 min):** [Watch Demo Video on Google Drive](https://drive.google.com/file/d/1ZRXKLgXlLvEV3RNmDbsVrAXJmclJ8IYf/view)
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
    end
  end

  R1 & R2 & R3 & R4 & R5 -->|MPI.Reduce SUM int64| R0
```

- **Cluster Nodes:** Three Debian Bookworm Docker containers (`node0`, `node1`, `node2`) connected over a user-defined bridge network (`clusternet`) with embedded DNS and passwordless Ed25519 SSH.
- **Process Placement (`src/distributed/hostfile`):** `2 slots` per node (`6` MPI ranks total), sharing the repository directory via bind mount (`.:/home/student/project`).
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
docker compose down
```

---

## 6. Results

Measured on **100,000,000 points** (`200` blocks × `500,000`, `seed=42`, **median** of 3 trials per configuration; Oracle `inside = 78,540,442`, $\pi = 3.141617680000$, $|\text{err}| = 2.503 \times 10^{-5}$):

| Framework | Workers | Median Time (s) | Min Time (s) | Speedup | Efficiency (%) | Oracle |
|---|---:|---:|---:|---:|---:|---|
| Serial | 1 | 1.7598 | 1.6945 | 1.00x | 100.0% | ORACLE |
| MPI | 1 | 1.7042 | 1.6318 | 1.03x | 103.3% | PASS |
| MPI | 2 | 1.0329 | 1.0295 | 1.70x | 85.2% | PASS |
| MPI | 4 | 0.6420 | 0.5976 | 2.74x | 68.5% | PASS |
| MPI | 6 | 0.5011 | 0.4711 | 3.51x | 58.5% | PASS |
| Ray | 1 | 1.8866 | 1.8850 | 0.93x | 93.3% | PASS |
| Ray | 2 | 1.1722 | 1.0849 | 1.50x | 75.1% | PASS |
| Ray | 4 | 0.7582 | 0.7445 | 2.32x | 58.0% | PASS |
| Ray | 6 | 0.6255 | 0.6011 | 2.81x | 46.9% | PASS |

![Speedup Chart](docs/speedup.png)

### Cloud Execution (GitHub Codespaces · Azure `6.8.0-1070-azure` · 2 vCPUs)
Executed remotely via `bash cloud_run.sh` (`100,000,000` points, 3 trials/config): `Serial = 2.2886s`, `MPI n=2 = 1.9662s (1.16x speedup)`, plateauing at `n=3..6` (`0.89x–1.04x`) due to the 2-vCPU hardware ceiling. All runs passed the Oracle check.

---

## 7. Correctness

To prove mathematical equivalence between Serial, MPI, and Ray regardless of worker count:
- Every block `b` is seeded deterministically via `np.random.SeedSequence([seed, b])` in `src/serial/mc_common.py`.
- `tests/test_correctness.py` executes `pi_serial.py`, `pi_mpi.py` (`n=4`), and `pi_ray.py` (`workers=4`) on the same input and seed, asserting exact equality on `total_inside` and `estimated_pi` and printing `PASS` (`inside_diff=0`, `|pi_diff|=0.000e+00`).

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
| 1 | 1.3575 | 36.83 | 1.00x | 100.0% |
| 2 | 0.8302 | 60.22 | 1.64x | 81.8% |
| 4 | 0.5046 | 99.09 | 2.69x | 67.3% |
| 6 | 0.5033 | 99.34 | 2.70x | 45.0% |

![Option Throughput](docs/option_throughput.png)

### Our Extension 2 — MPI vs. Ray on $\pi$ Estimation
We also implemented the exact same 100M-point $\pi$ workload in **Ray** (`src/distributed/pi_ray.py`). At `6` workers, MPI (`0.5011s`, `3.51x`) outperformed Ray (`0.6255s`, `2.81x`) because MPI uses direct C-level collective `Reduce` across pre-spawned ranks, whereas Ray incurs Python task-scheduling and Plasma object-store overhead.

- **Limitations:** Scaling efficiency drops from `85.2%` (`n=2`) to `58.5%` (`n=6`) on $\pi$—and plateaus at `~99.34 options/sec` from `n=4` to `n=6` on options—because CPU-bound processes contend once workers exceed physical CPU cores, and 50 per-option `Reduce` barriers add synchronization overhead.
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
