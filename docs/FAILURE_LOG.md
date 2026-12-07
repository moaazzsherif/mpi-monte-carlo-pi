# Failure Log — SCx61 Capstone

## Failure: Silent duplicate sampling and remainder drop in naive MPI Monte Carlo (`pi_mpi_buggy.py`)

- **Symptom**: Running `mpirun --hostfile src/distributed/hostfile -n 6 --tag-output python3 src/distributed/pi_mpi_buggy.py --points 100000000` exited with code `0`, all 3 containers showed `Up (healthy)` in `docker compose ps`, and the printed $\pi$ estimate appeared plausible (`3.141590045664`). However, comparing against the Serial Oracle failed:
  ```text
  Serial (1 proc) : inside=78,540,442, pi=3.141617680000, time=1.9816s
  MPI    (6 procs): inside=78,539,748, pi=3.141590045664, time=0.5005s
  Diffs           : inside_diff=694, |pi_diff|=2.763e-05
  FAIL: mismatch in ['total_points', 'total_inside', 'estimated_pi']
  ```

- **Hypotheses**:
  1. `MPI.Reduce` or `int32` overflow corrupted `total_inside` during summation across ranks.
  2. `total_points // size` truncated remainder points (`100,000,000 % 6 = 4`).
  3. All MPI ranks initialized the same RNG seed, generating identical random streams.

- **Tests**:
  1. Inspected per-rank stdout with `mpirun --tag-output`:
     ```text
     [1,1]<stdout>:rank 1: local_points=16,666,666 local_inside=13,089,958
     [1,3]<stdout>:rank 3: local_points=16,666,666 local_inside=13,089,958
     [1,0]<stdout>:rank 0: local_points=16,666,666 local_inside=13,089,958
     [1,2]<stdout>:rank 2: local_points=16,666,666 local_inside=13,089,958
     [1,5]<stdout>:rank 5: local_points=16,666,666 local_inside=13,089,958
     [1,4]<stdout>:rank 4: local_points=16,666,666 local_inside=13,089,958
     [1,0]<stdout>:[BUGGY MPI n=6] processed=99,999,996 (requested 100,000,000) inside=78,539,748
     ```
  2. Verified `6 * 13,089,958 = 78,539,748` — **refuted** reduction overflow, **confirmed** both Hypothesis 2 (`99,999,996 != 100,000,000`) and Hypothesis 3 (all 6 ranks produced identical `local_inside`).

- **Root cause**:
  1. `pi_mpi_buggy.py` seeded every rank with `np.random.default_rng(args.seed)` (`seed=42`), causing 6× duplicate sampling with zero variance reduction.
  2. Floor division `args.points // size` silently dropped `4` points when `100,000,000` was not divisible by `6`.

- **Fix**: Replaced per-rank `points // size` and `default_rng(seed)` with deterministic block partitioning (`mc.build_blocks`, `BLOCK_SIZE=500,000`), `SeedSequence([seed, block_id])` per block, strided assignment `blocks[rank::size]`, and `np.int64` reduction in `src/distributed/pi_mpi.py` (commit `b2b54b7` / refactored in `src/distributed/pi_mpi.py`).

- **Verification**:
  ```text
  $ python3 tests/test_correctness.py
  Serial (1)      : inside=7,855,333, pi=3.142133200000, time=0.1871s
  MPI    (4 procs): inside=7,855,333, pi=3.142133200000, time=0.0626s
  Ray    (4 wrkrs): inside=7,855,333, pi=3.142133200000, time=0.1790s
  PASS: MPI and Ray outputs are bit-identical to the Serial Oracle.
  ```

- **AI use**:
  - *Asked:* Given the `compare_pi.py` mismatch and `--tag-output` logs, identify the root causes and smallest deterministic fix.
  - *Proposed:* Block-based `SeedSequence([seed, block_id])` + strided `blocks[rank::size]` distribution so Serial, MPI, and Ray stay bit-identical.
  - *Verified/Rejected:* Verified per-rank duplication with `--tag-output` (`6 × 13,089,958`), rejected overflow hypothesis via exact arithmetic check, and verified the fix across `n = 1, 2, 4, 6` with `test_correctness.py` and `benchmarks/run_benchmarks.sh`.
