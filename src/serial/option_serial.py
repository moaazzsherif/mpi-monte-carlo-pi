"""Serial baseline for European Call Option pricing via Monte Carlo vs Black-Scholes."""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mc_common as mc
import option_common as oc


def main() -> None:
    parser = argparse.ArgumentParser(description="Serial Monte Carlo European Call Option Pricer")
    parser.add_argument("--S0", type=float, default=oc.DEFAULT_S0)
    parser.add_argument("--K", type=float, default=oc.DEFAULT_K)
    parser.add_argument("--r", type=float, default=oc.DEFAULT_R)
    parser.add_argument("--sigma", type=float, default=oc.DEFAULT_SIGMA)
    parser.add_argument("--T", type=float, default=oc.DEFAULT_T)
    parser.add_argument("--paths", type=int, default=oc.DEFAULT_PATHS)
    parser.add_argument("--block-size", type=int, default=oc.DEFAULT_BLOCK_SIZE)
    parser.add_argument("--seed", type=int, default=oc.DEFAULT_SEED)
    parser.add_argument("--out", type=str, default="option_serial.json")
    args = parser.parse_args()

    bs_price = oc.black_scholes_call(args.S0, args.K, args.r, args.sigma, args.T)
    blocks = oc.build_blocks(args.paths, args.block_size)

    t0 = time.perf_counter()
    sum_p = 0.0
    sum_p2 = 0.0
    for block_id, count in blocks:
        sp, sp2 = oc.simulate_block(args.seed, block_id, count, args.S0, args.K, args.r, args.sigma, args.T)
        sum_p += sp
        sum_p2 += sp2
    elapsed = time.perf_counter() - t0

    stats = oc.summarize_mc(sum_p, sum_p2, args.paths, args.r, args.T)
    in_ci = stats["ci_low"] <= bs_price <= stats["ci_high"]
    payload = {
        "mode": "serial",
        "processes": 1,
        "paths": args.paths,
        "seed": args.seed,
        "bs_price": bs_price,
        **stats,
        "in_95_ci": in_ci,
        "elapsed_sec": elapsed,
    }
    out_path = mc.save_result(args.out, payload)
    print(
        f"[OPTION SERIAL] paths={args.paths:,} BS={bs_price:.6f} "
        f"MC={stats['mc_price']:.6f} +/- {1.96*stats['std_err']:.6f} "
        f"95%CI=[{stats['ci_low']:.6f}, {stats['ci_high']:.6f}] in_CI={in_ci} "
        f"time={elapsed:.4f}s -> {out_path}"
    )


if __name__ == "__main__":
    main()
