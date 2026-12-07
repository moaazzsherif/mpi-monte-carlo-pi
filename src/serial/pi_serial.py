# Maintainer: Abdelrahman
"""Serial Oracle for Monte Carlo Estimation of Pi (1 process, no distribution)."""
import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mc_common as mc


def main() -> None:
    parser = argparse.ArgumentParser(description="Serial Monte Carlo Pi Oracle")
    parser.add_argument("--points", type=int, default=mc.DEFAULT_TOTAL_POINTS)
    parser.add_argument("--block-size", type=int, default=mc.DEFAULT_BLOCK_SIZE)
    parser.add_argument("--seed", type=int, default=mc.DEFAULT_SEED)
    parser.add_argument("--out", type=str, default="serial_oracle.json")
    args = parser.parse_args()

    blocks = mc.build_blocks(args.points, args.block_size)

    t0 = time.perf_counter()
    total_inside = 0
    for block_id, count in blocks:
        total_inside += mc.count_inside_block(args.seed, block_id, count)
    elapsed = time.perf_counter() - t0

    pi_est, abs_err = mc.estimate_pi(total_inside, args.points)
    payload = {
        "mode": "serial",
        "processes": 1,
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
        f"[SERIAL ORACLE] points={args.points:,} blocks={len(blocks)} "
        f"inside={total_inside:,} pi={pi_est:.12f} "
        f"err={abs_err:.3e} time={elapsed:.4f}s -> {out_path}"
    )


if __name__ == "__main__":
    main()
