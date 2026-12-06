# Maintainer: Mostafa Akram

"""Automated scaling benchmark for Monte Carlo Pi (Serial vs MPI n=1,2,3,4,6)."""
import argparse
import csv
import json
import statistics
import subprocess
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import mc_common as mc


def run_cmd(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        print(f"Command failed: {' '.join(cmd)}", file=sys.stderr)
        print(proc.stdout, file=sys.stderr)
        print(proc.stderr, file=sys.stderr)
        sys.exit(proc.returncode)


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark Serial vs MPI Monte Carlo Pi")
    parser.add_argument("--points", type=int, default=mc.DEFAULT_TOTAL_POINTS)
    parser.add_argument("--block-size", type=int, default=mc.DEFAULT_BLOCK_SIZE)
    parser.add_argument("--seed", type=int, default=mc.DEFAULT_SEED)
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--procs", type=int, nargs="+", default=[1, 2, 3, 4, 6])
    args = parser.parse_args()

    res_dir = mc.results_dir()

    # 1. Serial Oracle trials
    serial_times: list[float] = []
    oracle_inside = None
    oracle_pi = None
    for t in range(args.trials):
        run_cmd([
            "python3", "pi_serial.py",
            "--points", str(args.points),
            "--block-size", str(args.block_size),
            "--seed", str(args.seed),
            "--out", "bench_serial_tmp.json",
        ])
        data = json.loads((res_dir / "bench_serial_tmp.json").read_text(encoding="utf-8"))
        serial_times.append(data["elapsed_sec"])
        oracle_inside = data["total_inside"]
        oracle_pi = data["estimated_pi"]

    t_serial_mean = statistics.mean(serial_times)
    rows = [{
        "mode": "Serial",
        "processes": 1,
        "mean_time_s": t_serial_mean,
        "min_time_s": min(serial_times),
        "speedup": 1.0,
        "efficiency_pct": 100.0,
        "oracle_match": "ORACLE",
    }]

    # 2. MPI trials
    for n in args.procs:
        mpi_times: list[float] = []
        all_match = True
        for t in range(args.trials):
            run_cmd([
                "mpirun", "--hostfile", "hostfile", "-n", str(n),
                "python3", "pi_mpi.py",
                "--points", str(args.points),
                "--block-size", str(args.block_size),
                "--seed", str(args.seed),
                "--out", "bench_mpi_tmp.json",
            ])
            data = json.loads((res_dir / "bench_mpi_tmp.json").read_text(encoding="utf-8"))
            mpi_times.append(data["elapsed_sec"])
            if data["total_inside"] != oracle_inside or data["estimated_pi"] != oracle_pi:
                all_match = False

        t_mean = statistics.mean(mpi_times)
        speedup = t_serial_mean / t_mean
        efficiency = (speedup / n) * 100.0
        rows.append({
            "mode": f"MPI (n={n})",
            "processes": n,
            "mean_time_s": t_mean,
            "min_time_s": min(mpi_times),
            "speedup": speedup,
            "efficiency_pct": efficiency,
            "oracle_match": "PASS" if all_match else "FAIL",
        })

    # Clean temp files
    for tmp in ("bench_serial_tmp.json", "bench_mpi_tmp.json"):
        p = res_dir / tmp
        if p.exists():
            p.unlink()

    # Save CSV & JSON
    csv_path = res_dir / "scaling_results.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    json_path = res_dir / "scaling_results.json"
    json_path.write_text(json.dumps({
        "total_points": args.points,
        "block_size": args.block_size,
        "seed": args.seed,
        "trials": args.trials,
        "oracle_inside": oracle_inside,
        "oracle_pi": oracle_pi,
        "rows": rows,
    }, indent=2) + "\n", encoding="utf-8")

    # Plot chart
    mpi_rows = [r for r in rows if r["mode"].startswith("MPI")]
    procs = [r["processes"] for r in mpi_rows]
    times = [r["mean_time_s"] for r in mpi_rows]
    speedups = [r["speedup"] for r in mpi_rows]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5))

    ax1.plot(procs, times, marker="o", linewidth=2, color="#0f766e", label="MPI Mean Time")
    ax1.axhline(t_serial_mean, color="#dc2626", linestyle="--", linewidth=1.5, label=f"Serial ({t_serial_mean:.2f}s)")
    ax1.set_title(f"Execution Time vs Processes ({args.points:,} pts)")
    ax1.set_xlabel("Number of MPI Processes")
    ax1.set_ylabel("Wall-Clock Time (s)")
    ax1.set_xticks(procs)
    ax1.grid(True, linestyle=":", alpha=0.6)
    ax1.legend()

    ax2.plot(procs, speedups, marker="s", linewidth=2, color="#1d4ed8", label="Measured Speedup")
    ax2.plot(procs, procs, linestyle="--", color="#64748b", linewidth=1.5, label="Ideal Linear Speedup")
    ax2.set_title("Speedup vs Processes")
    ax2.set_xlabel("Number of MPI Processes")
    ax2.set_ylabel("Speedup (T_serial / T_parallel)")
    ax2.set_xticks(procs)
    ax2.grid(True, linestyle=":", alpha=0.6)
    ax2.legend()

    fig.tight_layout()
    chart_path = res_dir / "scaling_chart.png"
    fig.savefig(chart_path, dpi=150)

    # Print summary table
    print(f"\nBenchmark ({args.points:,} points, {args.trials} trials/config, pi={oracle_pi:.12f}):")
    print("| Mode | Processes | Mean Time (s) | Min Time (s) | Speedup | Efficiency (%) | Oracle |")
    print("|---|---:|---:|---:|---:|---:|---|")
    for r in rows:
        print(
            f"| {r['mode']} | {r['processes']} | {r['mean_time_s']:.4f} | "
            f"{r['min_time_s']:.4f} | {r['speedup']:.2f}x | {r['efficiency_pct']:.1f}% | {r['oracle_match']} |"
        )
    print(f"\nSaved: {csv_path}, {json_path}, {chart_path}")


if __name__ == "__main__":
    main()
