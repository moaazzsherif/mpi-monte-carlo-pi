"""Shared deterministic Monte Carlo helpers for Pi estimation."""
import json
import math
from pathlib import Path
import numpy as np

DEFAULT_TOTAL_POINTS = 100_000_000
DEFAULT_BLOCK_SIZE = 500_000
DEFAULT_SEED = 42


def project_root() -> Path:
    """Return the repository root directory."""
    return Path(__file__).resolve().parent.parent.parent


def build_blocks(total_points: int, block_size: int) -> list[tuple[int, int]]:
    """Split total_points into deterministic (block_id, count) chunks."""
    if total_points <= 0:
        raise ValueError("total_points must be positive")
    if block_size <= 0:
        raise ValueError("block_size must be positive")

    blocks: list[tuple[int, int]] = []
    remaining = total_points
    block_id = 0
    while remaining > 0:
        count = min(block_size, remaining)
        blocks.append((block_id, count))
        remaining -= count
        block_id += 1
    return blocks


def count_inside_block(seed: int, block_id: int, count: int) -> int:
    """Generate `count` deterministic random (x, y) points for block_id and count those inside unit quarter-circle."""
    rng = np.random.default_rng(np.random.SeedSequence([seed, block_id]))
    x = rng.random(count, dtype=np.float64)
    y = rng.random(count, dtype=np.float64)
    return int(np.count_nonzero((x * x + y * y) <= 1.0))


def benchmarks_dir() -> Path:
    """Return the benchmarks output directory."""
    p = project_root() / "benchmarks"
    p.mkdir(parents=True, exist_ok=True)
    return p


def save_result(filename: str, payload: dict) -> Path:
    """Write a JSON result payload to benchmarks/<filename>."""
    out_path = Path(filename)
    if not out_path.is_absolute():
        out_path = benchmarks_dir() / filename
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return out_path


def estimate_pi(total_inside: int, total_points: int) -> tuple[float, float]:
    """Compute pi estimate and absolute error against math.pi."""
    pi_est = 4.0 * float(total_inside) / float(total_points)
    return pi_est, abs(pi_est - math.pi)
