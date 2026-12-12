"""Benchmark European Call Option pricing throughput (options/sec) from 1 to 12 MPI ranks across 6 nodes."""
import argparse
import csv
import json
import statistics
import subprocess
import sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
BENCH_DIR = ROOT / "benchmarks"
DOCS_DIR = ROOT / "docs"


def run_cmd(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    if proc.returncode != 0:
        print(f"Command failed: {' '.join(cmd)}", file=sys.stderr)
        print(proc.stdout, file=sys.stderr)
        print(proc.stderr, file=sys.stderr)
        sys.exit(proc.returncode)


def main() -> None:
    parser = argparse.ArgumentParser(description="Option Pricing Throughput Benchmark (1 to 12 MPI ranks)")
    parser.add_argument("--options", type=int, default=50)
    parser.add_argument("--paths", type=int, default=1_000_000)
    parser.add_argument("--block-size", type=int, default=250_000)
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--workers", type=int, nargs="+", default=[1, 2, 4, 6, 8, 12])
    args = parser.parse_args()

    tmp_json = BENCH_DIR / "_opt_bench_tmp.json"
    rows = []

    # Single-option 20M-path accuracy check vs Black-Scholes
    run_cmd([
        "mpirun", "--hostfile", "src/distributed/hostfile", "-n", "6", "--map-by", "node",
        "python3", "src/distributed/option_mpi.py",
        "--paths", "20000000", "--block-size", "250000", "--options", "1",
        "--out", str(tmp_json),
    ])
    acc = json.loads(tmp_json.read_text(encoding="utf-8"))
    print(
        f"[Accuracy Check @ 20M paths] Black-Scholes={acc['bs_price']:.6f}, "
        f"MC={acc['mc_price']:.6f}, 95%CI=[{acc['ci_low']:.6f}, {acc['ci_high']:.6f}], "
        f"in_95_CI={acc['in_95_ci']}"
    )

    t_1_med = None
    for n in args.workers:
        times: list[float] = []
        tps: list[float] = []
        for _ in range(args.trials):
            run_cmd([
                "mpirun", "--hostfile", "src/distributed/hostfile", "-n", str(n),
                "--map-by", "node", "python3", "src/distributed/option_mpi.py",
                "--options", str(args.options),
                "--paths", str(args.paths),
                "--block-size", str(args.block_size),
                "--out", str(tmp_json),
            ])
            data = json.loads(tmp_json.read_text(encoding="utf-8"))
            times.append(data["elapsed_sec"])
            tps.append(data["options_per_sec"])

        med_t = statistics.median(times)
        med_ops = statistics.median(tps)
        if t_1_med is None:
            t_1_med = med_t
        speedup = t_1_med / med_t
        rows.append({
            "ranks": n,
            "options": args.options,
            "paths_per_option": args.paths,
            "median_time_s": med_t,
            "options_per_sec": med_ops,
            "speedup": speedup,
            "efficiency_pct": (speedup / n) * 100.0,
        })

    if tmp_json.exists():
        tmp_json.unlink()

    csv_path = BENCH_DIR / "option_results.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    ranks = [r["ranks"] for r in rows]
    ops = [r["options_per_sec"] for r in rows]

    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    ax.plot(ranks, ops, marker="o", linewidth=2.2, color="#0284c7", label="Measured Throughput")
    for x, y in zip(ranks, ops):
        ax.annotate(f"{y:.1f}", (x, y), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=9.5)
    ax.set_title(f"European Call Option Throughput ({args.paths:,} paths/option)")
    ax.set_xlabel("Number of MPI Ranks")
    ax.set_ylabel("Options Priced per Second")
    ax.set_xticks(ranks)
    ax.grid(True, linestyle=":", alpha=0.6)
    ax.legend()
    fig.tight_layout()
    chart_path = DOCS_DIR / "option_throughput.png"
    fig.savefig(chart_path, dpi=150)

    print(f"\nOption Throughput Benchmark ({args.options} options x {args.paths:,} paths, median of {args.trials} trials):")
    print("| MPI Ranks | Median Time (s) | Options / sec | Speedup | Efficiency (%) |")
    print("|---:|---:|---:|---:|---:|")
    for r in rows:
        print(
            f"| {r['ranks']} | {r['median_time_s']:.4f} | {r['options_per_sec']:.2f} | "
            f"{r['speedup']:.2f}x | {r['efficiency_pct']:.1f}% |"
        )
    print(f"\nSaved: {csv_path}, {chart_path}")


if __name__ == "__main__":
    main()
