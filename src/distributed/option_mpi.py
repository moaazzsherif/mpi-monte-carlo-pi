"""Parallel MPI European Call Option pricer & portfolio throughput benchmark."""
import argparse
import sys
from pathlib import Path
import numpy as np
from mpi4py import MPI

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "serial"))
import mc_common as mc
import option_common as oc


def main() -> None:
    parser = argparse.ArgumentParser(description="Parallel MPI Monte Carlo European Call Option Pricer")
    parser.add_argument("--S0", type=float, default=oc.DEFAULT_S0)
    parser.add_argument("--K", type=float, default=oc.DEFAULT_K)
    parser.add_argument("--r", type=float, default=oc.DEFAULT_R)
    parser.add_argument("--sigma", type=float, default=oc.DEFAULT_SIGMA)
    parser.add_argument("--T", type=float, default=oc.DEFAULT_T)
    parser.add_argument("--paths", type=int, default=oc.DEFAULT_PATHS)
    parser.add_argument("--block-size", type=int, default=oc.DEFAULT_BLOCK_SIZE)
    parser.add_argument("--seed", type=int, default=oc.DEFAULT_SEED)
    parser.add_argument("--options", type=int, default=1, help="Number of options in portfolio benchmark")
    parser.add_argument("--out", type=str, default="option_mpi.json")
    args = parser.parse_args()

    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    size = comm.Get_size()

    bs_price = oc.black_scholes_call(args.S0, args.K, args.r, args.sigma, args.T)
    blocks = oc.build_blocks(args.paths, args.block_size)
    my_blocks = blocks[rank::size]

    comm.Barrier()
    t0 = MPI.Wtime()

    local_sums = np.zeros(2, dtype=np.float64)
    total_sums = np.zeros(2, dtype=np.float64) if rank == 0 else None

    for opt_idx in range(args.options):
        opt_seed = args.seed + opt_idx
        sp_acc = 0.0
        sp2_acc = 0.0
        for block_id, count in my_blocks:
            sp, sp2 = oc.simulate_block(opt_seed, block_id, count, args.S0, args.K, args.r, args.sigma, args.T)
            sp_acc += sp
            sp2_acc += sp2
        local_sums[0] = sp_acc
        local_sums[1] = sp2_acc
        comm.Reduce(local_sums, total_sums, op=MPI.SUM, root=0)

    comm.Barrier()
    elapsed = float(MPI.Wtime() - t0)

    if rank == 0:
        stats = oc.summarize_mc(float(total_sums[0]), float(total_sums[1]), args.paths, args.r, args.T)
        in_ci = stats["ci_low"] <= bs_price <= stats["ci_high"]
        opts_per_sec = float(args.options) / elapsed
        payload = {
            "mode": "mpi",
            "processes": size,
            "options": args.options,
            "paths_per_option": args.paths,
            "seed": args.seed,
            "bs_price": bs_price,
            **stats,
            "in_95_ci": in_ci,
            "elapsed_sec": elapsed,
            "options_per_sec": opts_per_sec,
        }
        out_path = mc.save_result(args.out, payload)
        print(
            f"[OPTION MPI n={size}] options={args.options} paths/opt={args.paths:,} "
            f"BS={bs_price:.6f} MC={stats['mc_price']:.6f} "
            f"95%CI=[{stats['ci_low']:.6f}, {stats['ci_high']:.6f}] in_CI={in_ci} "
            f"time={elapsed:.4f}s throughput={opts_per_sec:.2f} options/s -> {out_path}",
            flush=True,
        )


if __name__ == "__main__":
    main()
