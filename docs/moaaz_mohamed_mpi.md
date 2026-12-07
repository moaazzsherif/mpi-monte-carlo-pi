MPI Parallelization & Oracle Verification (pi_mpi.py & compare_pi.py)

Author: Moaaz Mohamed
Role: MPI Workload Distribution, Collective Reduction & Oracle Verification

1. Workload Distribution (work/pi_mpi.py)

Initializes comm = MPI.COMM_WORLD, rank = comm.Get_rank(), and size = comm.Get_size().

Distributes the 200 deterministic blocks evenly across all ranks using strided slicing:

my_blocks = blocks[rank::size]

This ensures zero remainder points are dropped regardless of n.

2. Synchronization, Timing & Reduction

Calls comm.Barrier() before t0 = MPI.Wtime() and after the local block loop to measure true parallel wall-clock time.

Aggregates local_inside using 64-bit integers (np.int64) to prevent 32-bit overflow:

comm.Reduce(local_inside, total_inside_buf, op=MPI.SUM, root=0)

Rank 0 computes:

pi = 4 × total_inside / total_points

and saves results to results/mpi_result.json.

3. Oracle Verification (work/compare_pi.py)

Compares total_points, seed, block_size, total_inside, and estimated_pi against serial_oracle.json.

Verified inside_diff=0 and |pi_diff|=0.000e+00 (PASS) across all process counts:

n = 1, 2, 3, 4, 6
