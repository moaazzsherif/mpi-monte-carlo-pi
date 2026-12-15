"""Parallel MPI Stock Risk & European Call Option Engine (Finora)."""
import argparse
import math
import sys
from pathlib import Path
import numpy as np
from mpi4py import MPI

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "serial"))
import mc_common as mc  # noqa: E402
import option_common as oc  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Distributed Finora Stock Risk & Option MPI Pricer")
    parser.add_argument("--S0", type=float, default=oc.DEFAULT_S0)
    parser.add_argument("--K", type=float, default=oc.DEFAULT_K)
    parser.add_argument("--r", type=float, default=oc.DEFAULT_R)
    parser.add_argument("--sigma", type=float, default=oc.DEFAULT_SIGMA)
    parser.add_argument("--T", type=float, default=oc.DEFAULT_T)
    parser.add_argument("--target", type=float, default=None, help="Target price threshold for P(S_T >= target)")
    parser.add_argument("--paths", type=int, default=oc.DEFAULT_PATHS)
    parser.add_argument("--block-size", type=int, default=oc.DEFAULT_BLOCK_SIZE)
    parser.add_argument("--seed", type=int, default=oc.DEFAULT_SEED)
    parser.add_argument("--bins", type=int, default=40)
    parser.add_argument("--out", type=str, default="risk_mpi.json")
    args = parser.parse_args()

    target_px = args.target if args.target is not None else args.K
    comm = MPI.COMM_WORLD
    rank = comm.Get_rank()
    size = comm.Get_size()

    bs_price = oc.black_scholes_call(args.S0, args.K, args.r, args.sigma, args.T)
    blocks = oc.build_blocks(args.paths, args.block_size)
    my_blocks = blocks[rank::size]

    # Deterministic histogram range identical on every rank for O(1) MPI.Reduce SUM
    sqrt_t = math.sqrt(max(args.T, 1e-6))
    drift = (args.r - 0.5 * args.sigma * args.sigma) * args.T
    vol = args.sigma * sqrt_t
    hist_lo = max(0.0, args.S0 * math.exp(drift - 3.6 * vol))
    hist_hi = args.S0 * math.exp(drift + 3.6 * vol)
    bin_edges = np.linspace(hist_lo, hist_hi, args.bins + 1)

    comm.Barrier()
    t0 = MPI.Wtime()

    sp_acc = 0.0
    sp2_acc = 0.0
    st_acc = 0.0
    itm_cnt = 0
    tgt_cnt = 0
    local_hist = np.zeros(args.bins, dtype=np.int64)

    for block_id, count in my_blocks:
        rng = np.random.default_rng(np.random.SeedSequence([args.seed, block_id]))
        z = rng.standard_normal(count, dtype=np.float64)
        st = args.S0 * np.exp(drift + vol * z)
        payoff = np.maximum(st - args.K, 0.0)

        sp_acc += float(np.sum(payoff))
        sp2_acc += float(np.sum(payoff * payoff))
        st_acc += float(np.sum(st))
        itm_cnt += int(np.count_nonzero(st > args.K))
        tgt_cnt += int(np.count_nonzero(st >= target_px))

        clipped = np.clip(st, hist_lo, hist_hi - 1e-9)
        h_chunk, _ = np.histogram(clipped, bins=bin_edges)
        local_hist += h_chunk

    local_f = np.array([sp_acc, sp2_acc, st_acc], dtype=np.float64)
    total_f = np.zeros(3, dtype=np.float64) if rank == 0 else None
    local_i = np.array([itm_cnt, tgt_cnt], dtype=np.int64)
    total_i = np.zeros(2, dtype=np.int64) if rank == 0 else None
    total_hist = np.zeros(args.bins, dtype=np.int64) if rank == 0 else None

    comm.Reduce(local_f, total_f, op=MPI.SUM, root=0)
    comm.Reduce(local_i, total_i, op=MPI.SUM, root=0)
    comm.Reduce(local_hist, total_hist, op=MPI.SUM, root=0)

    comm.Barrier()
    elapsed = float(MPI.Wtime() - t0)

    if rank == 0:
        stats = oc.summarize_mc(float(total_f[0]), float(total_f[1]), args.paths, args.r, args.T)
        in_ci = stats["ci_low"] <= bs_price <= stats["ci_high"]
        expected_st = float(total_f[2]) / args.paths
        itm_prob = float(total_i[0]) / args.paths
        target_prob = float(total_i[1]) / args.paths

        # Estimate empirical 5th percentile (95% VaR price floor) from reduced histogram
        cum = np.cumsum(total_hist)
        cutoff_n = 0.05 * args.paths
        idx = int(np.searchsorted(cum, cutoff_n))
        idx = max(0, min(args.bins - 1, idx))
        var_95_price = float(0.5 * (bin_edges[idx] + bin_edges[idx + 1]))
        var_95_loss_pct = max(0.0, (args.S0 - var_95_price) / args.S0 * 100.0)

        bins_out = [
            {"lo": round(float(bin_edges[i]), 2), "hi": round(float(bin_edges[i + 1]), 2), "count": int(total_hist[i])}
            for i in range(args.bins)
        ]

        payload = {
            "mode": "mpi_risk",
            "processes": size,
            "paths": args.paths,
            "seed": args.seed,
            "S0": args.S0,
            "K": args.K,
            "r": args.r,
            "sigma": args.sigma,
            "T": args.T,
            "target": target_px,
            "bs_price": bs_price,
            **stats,
            "in_95_ci": in_ci,
            "expected_st": expected_st,
            "itm_prob_pct": itm_prob * 100.0,
            "target_prob_pct": target_prob * 100.0,
            "var_95_price": var_95_price,
            "var_95_loss_pct": var_95_loss_pct,
            "histogram": bins_out,
            "elapsed_sec": elapsed,
        }
        out_path = mc.save_result(args.out, payload)
        print(
            f"[FINORA RISK n={size}] paths={args.paths:,} BS={bs_price:.4f} MC={stats['mc_price']:.4f} "
            f"P(S_T>={target_px:.1f})={target_prob*100:.2f}% VaR95={var_95_price:.2f} time={elapsed:.4f}s -> {out_path}",
            flush=True,
        )


if __name__ == "__main__":
    main()
