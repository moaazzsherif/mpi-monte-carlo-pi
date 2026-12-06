# Monte Carlo Estimation of $\pi$ Using MPI

> A reproducible 3-node containerized Open MPI cluster estimating $\pi$ via deterministic block-based Monte Carlo sampling in Python (`mpi4py` + `NumPy`), verified bit-for-bit against a Serial Oracle and benchmarked across $n \in \{1, 2, 3, 4, 6\}$ processes.

**Course:** SCx61 Distributed Computing · **Faculty of Computers and Artificial Intelligence, Benha University**

---

## 1. Overview & Mathematical Model

We estimate $\pi$ by sampling $(x, y) \in [0, 1)^2$ inside a unit square containing a quarter-circle of radius $1$:

$$\pi \approx 4 \times \frac{\text{Inside Points}}{\text{Total Points}}, \quad \text{where } x^2 + y^2 \le 1$$

To guarantee **100% bit-identical reproducibility** against the single-process Serial Oracle (`pi_serial.py`) regardless of process count $n$:
- `total_points` is partitioned into fixed-size blocks (`BLOCK_SIZE = 500,000`, with any remainder in the final block).
- Each block `b` is seeded deterministically with `np.random.SeedSequence([seed, b])`.
- MPI ranks process strided blocks `blocks[rank::size]`, synchronize with `comm.Barrier()`, measure wall-clock time via `MPI.Wtime()`, and aggregate `local_inside` (`np.int64`) using `comm.Reduce(..., op=MPI.SUM, root=0)`.

---

## 2. Cluster Architecture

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

---

## 3. Scaling Benchmark & Oracle Verification

Measured on **100,000,000 points** (`200` blocks × `500,000`, `seed=42`, averaged over 3 trials per configuration):
- **Oracle Result:** `total_inside = 78,540,442`, `estimated_pi = 3.141617680000` (`|err| = 2.503e-05`)

| Mode | Processes | Mean Time (s) | Min Time (s) | Speedup | Efficiency (%) | Oracle |
|---|---:|---:|---:|---:|---:|---|
| Serial | 1 | 2.0280 | 1.9563 | 1.00x | 100.0% | ORACLE |
| MPI (n=1) | 1 | 1.7965 | 1.7546 | 1.13x | 112.9% | PASS |
| MPI (n=2) | 2 | 0.9836 | 0.9298 | 2.06x | 103.1% | PASS |
| MPI (n=3) | 3 | 0.7794 | 0.7703 | 2.60x | 86.7% | PASS |
| MPI (n=4) | 4 | 0.6435 | 0.6022 | 3.15x | 78.8% | PASS |
| MPI (n=6) | 6 | 0.5153 | 0.4612 | 3.94x | 65.6% | PASS |

![Scaling Chart](results/scaling_chart.png)

### Cloud Execution Results (GitHub Codespaces · Azure `6.8.0-1070-azure` · 2 vCPUs)

Executed remotely via `bash cloud_run.sh` (`100,000,000` points, 3 trials/config):

| Mode | Processes | Mean Time (s) | Min Time (s) | Speedup | Efficiency (%) | Oracle |
|---|---:|---:|---:|---:|---:|---|
| Serial | 1 | 2.2886 | 2.1369 | 1.00x | 100.0% | ORACLE |
| MPI (n=1) | 1 | 2.2996 | 2.0981 | 1.00x | 99.5% | PASS |
| MPI (n=2) | 2 | 1.9662 | 1.7037 | 1.16x | 58.2% | PASS |
| MPI (n=3) | 3 | 2.5791 | 2.3744 | 0.89x | 29.6% | PASS |
| MPI (n=4) | 4 | 2.2933 | 2.0005 | 1.00x | 24.9% | PASS |
| MPI (n=6) | 6 | 2.2008 | 1.9531 | 1.04x | 17.3% | PASS |

> **Engineering Observation:** On a 2-vCPU cloud VM (`nproc = 2`), speedup peaks at `n=2` (`1.16x`) and plateaus for `n >= 3` (`0.89x–1.04x`) due to OS context-switching and CPU contention—directly contrasting with the multi-core local run (`3.94x` at `n=6`).

---

## 4. Incident & Evidence-Driven Debugging

During development, a naive MPI implementation (`work/pi_mpi_buggy.py`) passed exit-code checks on a healthy cluster yet failed Oracle verification (`inside_diff=694`). Per-rank `--tag-output` inspection proved all 6 ranks were generating identical RNG streams (`13,089,958` each) and dropping `100,000,000 % 6 = 4` remainder points.

See the full evidence trail, root cause analysis, and verified fix in [INCIDENT.md](INCIDENT.md).

---

## 5. How to Run

### 1) Start the 3-Node Cluster
```bash
cd config
docker compose up -d --build --wait
docker compose ps
```

### 2) Verify Cluster & Shared Storage
```bash
docker compose exec -u student -w /home/student/work node0 bash -lc "mpirun --hostfile hostfile -n 6 hostname"
```

### 3) Run Serial Oracle & Parallel MPI
```bash
docker compose exec -u student -w /home/student/work node0 bash -lc "
  python3 pi_serial.py --points 100000000 &&
  mpirun --hostfile hostfile -n 6 python3 pi_mpi.py --points 100000000 &&
  python3 compare_pi.py
"
```

### 4) Run Full Scaling Benchmark
```bash
docker compose exec -u student -w /home/student/work node0 python3 benchmark.py --points 100000000 --trials 3
```

---

## 6. Team Division (5 Members)

| Member | Responsibility | Key Files |
|---|---|---|
| **Moaaz Sherif** | Architecture, Incident Debugging & Cloud Deployment | `INCIDENT.md`, `AI_LOG.md`, `cloud_run.sh`, `CLOUD_SETUP.md`, `evidence/cloud/` |
| **Abdelrahman** | Monte Carlo Math, Deterministic RNG & Serial Oracle | `work/mc_common.py`, `work/pi_serial.py`, `docs/abdelrahman_serial_oracle.md` |
| **Moaaz Mohamed** | MPI Parallelization, `MPI.Reduce` & Oracle Verification | `work/pi_mpi.py`, `work/compare_pi.py`, `docs/moaaz_mohamed_mpi.md` |
| **Makram** | Docker 3-Node Cluster, SSH & Hostfile Networking | `config/compose.yaml`, `source_code/`, `work/hostfile`, `docs/makram_cluster.md` |
| **Mostafa Akram** | Scaling Benchmarks, Speedup/Efficiency & Charts | `work/benchmark.py`, `results/scaling_results.csv`, `results/scaling_chart.png`, `docs/mostafa_benchmark.md` |
