# Maintainer: Moaaz Mohamed
"""Parallel Monte Carlo Estimation of Pi using mpi4py + deterministic blocks."""
import argparse
import sys
from pathlib import Path
import numpy as np
from mpi4py import MPI

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "serial"))
import mc_common as mc


def main() -> None:
    parser = argparse.ArgumentParser(description="Parallel MPI Monte Carlo Pi")
    parser.add_argument("--points", type=int, default=mc.DEFAULT_TOTAL_POINTS)
    parser.add_argument("--block-size", type=int, default=mc.DEFAULT_BLOCK_SIZE)
    parser.add_argument("--seed", type=int, default=mc.DEFAULT_SEED)
    parser.add_argument("--out", type=str, default="mpi_result.json")
    args = parser.parse_args()

    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    size = comm.Get_size()

    blocks = mc.build_blocks(args.points, args.block_size)
    my_blocks = blocks[rank::size]

    comm.Barrier()
    t0 = MPI.Wtime()

    local_inside = np.zeros(1, dtype=np.int64)
    count_sum = 0
    for block_id, count in my_blocks:
        count_sum += mc.count_inside_block(args.seed, block_id, count)
    local_inside[0] = count_sum

    comm.Barrier()
    t1 = MPI.Wtime()
    elapsed = float(t1 - t0)

    total_inside_buf = np.zeros(1, dtype=np.int64) if rank == 0 else None
    comm.Reduce(local_inside, total_inside_buf, op=MPI.SUM, root=0)

    if rank == 0:
        total_inside = int(total_inside_buf[0])
        pi_est, abs_err = mc.estimate_pi(total_inside, args.points)
        payload = {
            "mode": "mpi",
            "processes": size,
            "total_points": args.points,
            "block_size": args.block_size,
            "num_blocks": len(blocks),
            "seed": args.seed,
            "total_inside": total_inside,
            "estimated_pi": pi_est,
            "abs_error": abs_err,
            "elapsed_sec": elapsed,
        }
        out_path = mc.save_result(args.out, payload)
        print(
            f"[MPI n={size}] points={args.points:,} blocks={len(blocks)} "
            f"inside={total_inside:,} pi={pi_est:.12f} "
            f"err={abs_err:.3e} time={elapsed:.4f}s -> {out_path}",
            flush=True,
        )


if __name__ == "__main__":
    main()
