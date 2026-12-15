"""End-to-end correctness check: Serial Oracle == MPI == Ray (exact match)."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCH_DIR = ROOT / "benchmarks"


def run_cmd(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True)
    if proc.returncode != 0:
        print(f"Command failed: {' '.join(cmd)}", file=sys.stderr)
        print(proc.stdout, file=sys.stderr)
        print(proc.stderr, file=sys.stderr)
        sys.exit(proc.returncode)


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify Serial == MPI == Ray")
    parser.add_argument("--points", type=int, default=10_000_000)
    parser.add_argument("--block-size", type=int, default=500_000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--option-paths", type=int, default=20_000_000)
    args = parser.parse_args()

    s_out = BENCH_DIR / "test_serial.json"
    m_out = BENCH_DIR / "test_mpi.json"
    r_out = BENCH_DIR / "test_ray.json"

    run_cmd([
        "python3", "src/serial/pi_serial.py",
        "--points", str(args.points), "--block-size", str(args.block_size),
        "--seed", str(args.seed), "--out", str(s_out),
    ])
    run_cmd([
        "mpirun", "--hostfile", "src/distributed/hostfile", "-n", str(args.workers),
        "--map-by", "node", "python3", "src/distributed/pi_mpi.py",
        "--points", str(args.points), "--block-size", str(args.block_size),
        "--seed", str(args.seed), "--out", str(m_out),
    ])
    run_cmd([
        "python3", "src/distributed/pi_ray.py",
        "--points", str(args.points), "--block-size", str(args.block_size),
        "--seed", str(args.seed), "--workers", str(args.workers),
        "--out", str(r_out),
    ])

    s = json.loads(s_out.read_text(encoding="utf-8"))
    m = json.loads(m_out.read_text(encoding="utf-8"))
    r = json.loads(r_out.read_text(encoding="utf-8"))

    for tmp in (s_out, m_out, r_out):
        if tmp.exists():
            tmp.unlink()

    print(f"Serial (1)      : inside={s['total_inside']:,}, pi={s['estimated_pi']:.12f}, time={s['elapsed_sec']:.4f}s")
    print(f"MPI    ({args.workers} procs): inside={m['total_inside']:,}, pi={m['estimated_pi']:.12f}, time={m['elapsed_sec']:.4f}s")
    print(f"Ray    ({args.workers} wrkrs): inside={r['total_inside']:,}, pi={r['estimated_pi']:.12f}, time={r['elapsed_sec']:.4f}s")

    mpi_ok = (s["total_inside"] == m["total_inside"]) and (s["estimated_pi"] == m["estimated_pi"])
    ray_ok = (s["total_inside"] == r["total_inside"]) and (s["estimated_pi"] == r["estimated_pi"])

    if not (mpi_ok and ray_ok):
        print(f"FAIL: mpi_ok={mpi_ok}, ray_ok={ray_ok}")
        sys.exit(1)

    print("PASS: MPI and Ray Pi outputs are bit-identical to the Serial Oracle.")

    # Option Pricing correctness check (Serial == MPI and Black-Scholes inside 95% CI)
    os_out = BENCH_DIR / "test_opt_serial.json"
    om_out = BENCH_DIR / "test_opt_mpi.json"
    run_cmd([
        "python3", "src/serial/option_serial.py",
        "--paths", str(args.option_paths), "--block-size", "250000", "--seed", str(args.seed), "--out", str(os_out),
    ])
    run_cmd([
        "mpirun", "--hostfile", "src/distributed/hostfile", "-n", str(args.workers),
        "--map-by", "node", "python3", "src/distributed/option_mpi.py",
        "--paths", str(args.option_paths), "--block-size", "250000", "--seed", str(args.seed), "--out", str(om_out),
    ])
    os_data = json.loads(os_out.read_text(encoding="utf-8"))
    om_data = json.loads(om_out.read_text(encoding="utf-8"))
    for tmp in (os_out, om_out):
        if tmp.exists():
            tmp.unlink()

    opt_match = abs(os_data["mc_price"] - om_data["mc_price"]) < 1e-12
    print(
        f"Option (20M)    : BS={om_data['bs_price']:.6f}, MC={om_data['mc_price']:.6f}, "
        f"95%CI=[{om_data['ci_low']:.6f}, {om_data['ci_high']:.6f}], in_95_CI={om_data['in_95_ci']}"
    )
    if not (opt_match and om_data["in_95_ci"]):
        print("FAIL: Option pricing mismatch or Black-Scholes outside 95% CI.")
        sys.exit(1)

    print("PASS: Option Serial == MPI and Black-Scholes lies inside 95% CI.")


if __name__ == "__main__":
    main()
