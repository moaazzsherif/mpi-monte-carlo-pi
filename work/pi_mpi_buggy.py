"""Buggy naive MPI Monte Carlo Pi (for Incident Reproduction).

Demonstrates two classic distributed Monte Carlo bugs:
1) Identical RNG seed across all ranks -> 6x duplicate work, no variance reduction.
2) Integer floor division (points // size) -> silently drops remainder points.
"""
import argparse
import numpy as np
from mpi4py import MPI
import mc_common as mc


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--points", type=int, default=mc.DEFAULT_TOTAL_POINTS)
    parser.add_argument("--seed", type=int, default=mc.DEFAULT_SEED)
    parser.add_argument("--out", type=str, default="mpi_buggy.json")
    args = parser.parse_args()

    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    size = comm.Get_size()

    # BUG 1: floor division drops (points % size) points
    local_points = args.points // size

    # BUG 2: every rank uses the exact same seed -> identical random streams!
    rng = np.random.default_rng(args.seed)

    comm.Barrier()
    t0 = MPI.Wtime()

    local_inside = np.zeros(1, dtype=np.int64)
    remaining = local_points
    inside_sum = 0
    while remaining > 0:
        chunk = min(mc.DEFAULT_BLOCK_SIZE, remaining)
        x = rng.random(chunk, dtype=np.float64)
        y = rng.random(chunk, dtype=np.float64)
        inside_sum += int(np.count_nonzero((x * x + y * y) <= 1.0))
        remaining -= chunk
    local_inside[0] = inside_sum

    print(f"rank {rank}: local_points={local_points:,} local_inside={inside_sum:,}", flush=True)

    comm.Barrier()
    elapsed = float(MPI.Wtime() - t0)

    total_inside_buf = np.zeros(1, dtype=np.int64) if rank == 0 else None
    comm.Reduce(local_inside, total_inside_buf, op=MPI.SUM, root=0)

    if rank == 0:
        total_inside = int(total_inside_buf[0])
        actual_points = local_points * size
        pi_est, abs_err = mc.estimate_pi(total_inside, actual_points)
        mc.save_result(args.out, {
            "mode": "mpi_buggy",
            "processes": size,
            "total_points": actual_points,
            "block_size": mc.DEFAULT_BLOCK_SIZE,
            "seed": args.seed,
            "total_inside": total_inside,
            "estimated_pi": pi_est,
            "abs_error": abs_err,
            "elapsed_sec": elapsed,
        })
        print(
            f"[BUGGY MPI n={size}] processed={actual_points:,} (requested {args.points:,}) "
            f"inside={total_inside:,} pi={pi_est:.12f} err={abs_err:.3e} time={elapsed:.4f}s",
            flush=True,
        )


if __name__ == "__main__":
    main()
