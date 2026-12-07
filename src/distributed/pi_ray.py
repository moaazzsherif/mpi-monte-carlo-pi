"""Ray-based Monte Carlo Estimation of Pi (Extension: MPI vs Ray comparison)."""
import argparse
import os
import sys
import time
from pathlib import Path
import ray

SERIAL_DIR = str(Path(__file__).resolve().parent.parent / "serial")
sys.path.insert(0, SERIAL_DIR)
import mc_common as mc


@ray.remote
def count_blocks_remote(seed: int, batch: list[tuple[int, int]]) -> int:
    """Execute a batch of deterministic Monte Carlo blocks on a Ray worker."""
    sys.path.insert(0, SERIAL_DIR)
    import mc_common as mc_worker

    total = 0
    for block_id, count in batch:
        total += mc_worker.count_inside_block(seed, block_id, count)
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description="Ray Monte Carlo Pi")
    parser.add_argument("--points", type=int, default=mc.DEFAULT_TOTAL_POINTS)
    parser.add_argument("--block-size", type=int, default=mc.DEFAULT_BLOCK_SIZE)
    parser.add_argument("--seed", type=int, default=mc.DEFAULT_SEED)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--out", type=str, default="ray_result.json")
    args = parser.parse_args()

    blocks = mc.build_blocks(args.points, args.block_size)

    ray_addr = os.environ.get("RAY_ADDRESS")
    if ray_addr:
        ray.init(address=ray_addr, ignore_reinit_error=True, log_to_driver=False)
    else:
        ray.init(num_cpus=args.workers, ignore_reinit_error=True, log_to_driver=False)

    try:
        batches = [blocks[w::args.workers] for w in range(args.workers)]
        t0 = time.perf_counter()
        futures = [count_blocks_remote.remote(args.seed, b) for b in batches]
        total_inside = sum(ray.get(futures))
        elapsed = time.perf_counter() - t0
    finally:
        ray.shutdown()

    pi_est, abs_err = mc.estimate_pi(total_inside, args.points)
    payload = {
        "mode": "ray",
        "processes": args.workers,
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
        f"[RAY n={args.workers}] points={args.points:,} blocks={len(blocks)} "
        f"inside={total_inside:,} pi={pi_est:.12f} "
        f"err={abs_err:.3e} time={elapsed:.4f}s -> {out_path}",
        flush=True,
    )


if __name__ == "__main__":
    main()
