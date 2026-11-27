# Incident Report: Silent Duplicate Sampling & Remainder Drop in Parallel MPI Monte Carlo

**Author:** Moaaz Sherif  
**Classification:** Silent Correctness Failure / Duplicate RNG Streams & Workload Truncation  
**Impact:** 6x redundant random sampling (zero variance reduction) + silent drop of `total_points % size` points + Oracle verification failure  

---

## 1. Summary

During initial parallelization of the Monte Carlo $\pi$ estimation across 6 MPI ranks (`node0`, `node1`, `node2`), the MPI job exited with status `0`, all containers reported `Up (healthy)`, and the printed $\pi$ estimate appeared plausible (`3.141590045664`). However, automated verification against the Serial Oracle (`compare_pi.py`) failed with a mismatch in `total_points`, `total_inside`, and `estimated_pi`.

---

## 2. Symptoms

- **Command Executed:**
  ```bash
  mpirun --hostfile hostfile -n 6 --tag-output python3 pi_mpi_buggy.py --points 100000000
  python3 compare_pi.py --mpi mpi_buggy.json
  ```
- **Cluster Health (`docker compose ps`):**
  ```text
  NAME                  IMAGE               COMMAND                  SERVICE   CREATED          STATUS                    PORTS
  scx61-mc-pi-node0-1   scx61-mc-pi-node0   "/usr/local/bin/entr…"   node0     19 minutes ago   Up 19 minutes (healthy)   0.0.0.0:2222->22/tcp, [::]:2222->22/tcp
  scx61-mc-pi-node1-1   scx61-mc-pi-node1   "/usr/local/bin/entr…"   node1     19 minutes ago   Up 18 minutes (healthy)   22/tcp
  scx61-mc-pi-node2-1   scx61-mc-pi-node2   "/usr/local/bin/entr…"   node2     19 minutes ago   Up 18 minutes (healthy)   22/tcp
  ```
- **Failure Output:**
  ```text
  Serial (1 proc) : inside=78,540,442, pi=3.141617680000, time=1.9816s
  MPI    (6 procs): inside=78,539,748, pi=3.141590045664, time=0.5005s
  Diffs           : inside_diff=694, |pi_diff|=2.763e-05
  FAIL: mismatch in ['total_points', 'total_inside', 'estimated_pi']
  ```

---

## 3. Diagnostic Evidence Trail

### Hypothesis 1: `MPI_Reduce` or `int32` overflow corrupted the sum
- **Test:** Inspect per-rank `local_points` and `local_inside` using `mpirun --tag-output`.
- **Observed Output:**
  ```text
  [1,1]<stdout>:rank 1: local_points=16,666,666 local_inside=13,089,958
  [1,3]<stdout>:rank 3: local_points=16,666,666 local_inside=13,089,958
  [1,0]<stdout>:rank 0: local_points=16,666,666 local_inside=13,089,958
  [1,2]<stdout>:rank 2: local_points=16,666,666 local_inside=13,089,958
  [1,5]<stdout>:rank 5: local_points=16,666,666 local_inside=13,089,958
  [1,4]<stdout>:rank 4: local_points=16,666,666 local_inside=13,089,958
  [1,0]<stdout>:[BUGGY MPI n=6] processed=99,999,996 (requested 100,000,000) inside=78,539,748 pi=3.141590045664 err=2.608e-06 time=0.5005s
  ```
- **Verdict:** **Refuted** overflow (`6 × 13,089,958 = 78,539,748`, exact sum), **Confirmed** two silent bugs:
  1. Every single rank produced the **exact same** `local_inside = 13,089,958`!
  2. `processed = 99,999,996` instead of `100,000,000` (4 points silently dropped).

---

## 4. Root Cause Analysis

1. **Identical RNG Streams Across Ranks:**  
   `pi_mpi_buggy.py` initialized `rng = np.random.default_rng(args.seed)` with the same `seed=42` on every MPI rank. All 6 ranks generated the exact same 16,666,666 `(x, y)` pairs—doing 6× redundant work with zero statistical convergence improvement over a single 16.6M-point run.
2. **Floor Division Remainder Drop:**  
   `local_points = args.points // size` truncated `100,000,000 // 6 = 16,666,666`, silently dropping `100,000,000 % 6 = 4` points.

---

## 5. Fix & Verification

### Fix Applied (`mc_common.py` + `pi_mpi.py`)
1. Partition `total_points` into deterministic blocks (`BLOCK_SIZE = 500,000`, with any remainder in the final block) via `mc.build_blocks(total_points, block_size)` so **zero points are dropped**.
2. Seed each block deterministically by its global `block_id` (`np.random.default_rng(np.random.SeedSequence([seed, block_id]))`) and distribute blocks across ranks via `blocks[rank::size]`.

### Verification Against Serial Oracle
```text
[MPI n=6] points=100,000,000 blocks=200 inside=78,540,442 pi=3.141617680000 err=2.503e-05 time=0.5155s -> /home/student/results/mpi_result.json
Serial (1 proc) : inside=78,540,442, pi=3.141617680000, time=1.9816s
MPI    (6 procs): inside=78,540,442, pi=3.141617680000, time=0.5155s
Diffs           : inside_diff=0, |pi_diff|=0.000e+00
PASS: MPI output is bit-identical to the Serial Oracle.
```
- **Regression Check:** Verified across `n = 1, 2, 3, 4, 6` in `benchmark.py` — every configuration returned `PASS` with `0` difference from the Serial Oracle.
