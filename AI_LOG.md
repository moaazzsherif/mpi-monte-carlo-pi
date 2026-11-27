# AI Interaction & Verification Log

**Methodology:** AI Proposes, Engineer Verifies  

---

## 1. Architecture & Determinism Design
- **Proposal:** Use block-based `np.random.SeedSequence([seed, block_id])` partitioning in `mc_common.py` instead of per-rank seeds so parallel MPI runs produce bit-identical results to the single-process Serial Oracle.
- **Verification:** Executed `pi_serial.py` and `pi_mpi.py` across `n = 1, 2, 3, 4, 6` processes via `benchmark.py` and verified `inside_diff=0` and `|pi_diff|=0.000e+00` (`PASS`) on every configuration.

## 2. Incident Diagnosis (`pi_mpi_buggy.py`)
- **Symptom:** `compare_pi.py` reported `FAIL: mismatch in ['total_points', 'total_inside', 'estimated_pi']` despite healthy containers (`docker compose ps`) and exit code `0`.
- **Verification:** Ran `mpirun --hostfile hostfile -n 6 --tag-output python3 pi_mpi_buggy.py --points 100000000`, which proved all 6 ranks produced identical `local_inside=13,089,958` and `local_points=16,666,666` (`99,999,996 != 100,000,000`).
- **Resolution:** Verified `pi_mpi.py` fixed both bugs with `compare_pi.py` returning `PASS`.
