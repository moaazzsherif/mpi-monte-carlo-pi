# Maintainer: Mostafa Akram
"""Scaling benchmark: Serial vs MPI vs Ray (1, 2, 4, 6, 8, 12 workers x 3 runs, median)."""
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
    parser = argparse.ArgumentParser(description="Benchmark Serial vs MPI vs Ray")
    parser.add_argument("--points", type=int, default=100_000_000)
    parser.add_argument("--block-size", type=int, default=500_000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--workers", type=int, nargs="+", default=[1, 2, 4, 6, 8, 12])
    args = parser.parse_args()

    BENCH_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    tmp_json = BENCH_DIR / "_bench_tmp.json"

    # 1. Serial baseline
    serial_times: list[float] = []
    oracle_inside = None
    oracle_pi = None
    for _ in range(args.trials):
        run_cmd([
            "python3", "src/serial/pi_serial.py",
            "--points", str(args.points), "--block-size", str(args.block_size),
            "--seed", str(args.seed), "--out", str(tmp_json),
        ])
        data = json.loads(tmp_json.read_text(encoding="utf-8"))
        serial_times.append(data["elapsed_sec"])
        oracle_inside = data["total_inside"]
        oracle_pi = data["estimated_pi"]

    t_serial_med = statistics.median(serial_times)
    rows = [{
        "framework": "Serial",
        "workers": 1,
        "median_time_s": t_serial_med,
        "min_time_s": min(serial_times),
        "speedup": 1.0,
        "efficiency_pct": 100.0,
        "oracle_match": "ORACLE",
    }]

    # 2. MPI runs
    for n in args.workers:
        times: list[float] = []
        ok = True
        for _ in range(args.trials):
            run_cmd([
                "mpirun", "--hostfile", "src/distributed/hostfile", "-n", str(n),
                "--map-by", "node", "python3", "src/distributed/pi_mpi.py",
                "--points", str(args.points), "--block-size", str(args.block_size),
                "--seed", str(args.seed), "--out", str(tmp_json),
            ])
            data = json.loads(tmp_json.read_text(encoding="utf-8"))
            times.append(data["elapsed_sec"])
            if data["total_inside"] != oracle_inside or data["estimated_pi"] != oracle_pi:
                ok = False

        t_med = statistics.median(times)
        speedup = t_serial_med / t_med
        rows.append({
            "framework": "MPI",
            "workers": n,
            "median_time_s": t_med,
            "min_time_s": min(times),
            "speedup": speedup,
            "efficiency_pct": (speedup / n) * 100.0,
            "oracle_match": "PASS" if ok else "FAIL",
        })

    # 3. Ray runs (Extension)
    for n in args.workers:
        times = []
        ok = True
        for _ in range(args.trials):
            run_cmd([
                "python3", "src/distributed/pi_ray.py",
                "--points", str(args.points), "--block-size", str(args.block_size),
                "--seed", str(args.seed), "--workers", str(n),
                "--out", str(tmp_json),
            ])
            data = json.loads(tmp_json.read_text(encoding="utf-8"))
            times.append(data["elapsed_sec"])
            if data["total_inside"] != oracle_inside or data["estimated_pi"] != oracle_pi:
                ok = False

        t_med = statistics.median(times)
        speedup = t_serial_med / t_med
        rows.append({
            "framework": "Ray",
            "workers": n,
            "median_time_s": t_med,
            "min_time_s": min(times),
            "speedup": speedup,
            "efficiency_pct": (speedup / n) * 100.0,
            "oracle_match": "PASS" if ok else "FAIL",
        })

    if tmp_json.exists():
        tmp_json.unlink()

    csv_path = BENCH_DIR / "results.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    # Plot Speedup & Execution Time (MPI vs Ray)
    mpi_rows = [r for r in rows if r["framework"] == "MPI"]
    ray_rows = [r for r in rows if r["framework"] == "Ray"]
    w_list = [r["workers"] for r in mpi_rows]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.6))

    ax1.plot(w_list, [r["median_time_s"] for r in mpi_rows], marker="o", linewidth=2, color="#0f766e", label="MPI (6-node)")
    ax1.plot(w_list, [r["median_time_s"] for r in ray_rows], marker="^", linewidth=2, color="#7c3aed", label="Ray (@ray.remote)")
    ax1.axhline(t_serial_med, color="#dc2626", linestyle="--", linewidth=1.5, label=f"Serial ({t_serial_med:.2f}s)")
    ax1.set_title(f"Median Execution Time ({args.points:,} pts)")
    ax1.set_xlabel("Workers / Processes")
    ax1.set_ylabel("Wall-Clock Time (s)")
    ax1.set_xticks(w_list)
    ax1.grid(True, linestyle=":", alpha=0.6)
    ax1.legend()

    ax2.plot(w_list, [r["speedup"] for r in mpi_rows], marker="o", linewidth=2, color="#0f766e", label="MPI Speedup")
    ax2.plot(w_list, [r["speedup"] for r in ray_rows], marker="^", linewidth=2, color="#7c3aed", label="Ray Speedup")
    ax2.plot(w_list, w_list, linestyle="--", color="#64748b", linewidth=1.5, label="Ideal Linear Speedup")
    ax2.set_title("Speedup: MPI vs Ray")
    ax2.set_xlabel("Workers / Processes")
    ax2.set_ylabel("Speedup (T_serial / T_parallel)")
    ax2.set_xticks(w_list)
    ax2.grid(True, linestyle=":", alpha=0.6)
    ax2.legend()

    fig.tight_layout()
    chart_path = DOCS_DIR / "speedup.png"
    fig.savefig(chart_path, dpi=150)

    print(f"\nBenchmark ({args.points:,} points, {args.trials} trials/config, median, pi={oracle_pi:.12f}):")
    print("| Framework | Workers | Median Time (s) | Min Time (s) | Speedup | Efficiency (%) | Oracle |")
    print("|---|---:|---:|---:|---:|---:|---|")
    for r in rows:
        print(
            f"| {r['framework']} | {r['workers']} | {r['median_time_s']:.4f} | "
            f"{r['min_time_s']:.4f} | {r['speedup']:.2f}x | {r['efficiency_pct']:.1f}% | {r['oracle_match']} |"
        )
    print(f"\nSaved: {csv_path}, {chart_path}")


if __name__ == "__main__":
    main()
