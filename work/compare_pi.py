"""Verify that Parallel MPI Monte Carlo Pi matches the Serial Oracle."""
import argparse
import json
import sys
import mc_common as mc


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare MPI Pi result against Serial Oracle")
    parser.add_argument("--serial", type=str, default="serial_oracle.json")
    parser.add_argument("--mpi", type=str, default="mpi_result.json")
    args = parser.parse_args()

    res_dir = mc.results_dir()
    serial_data = json.loads((res_dir / args.serial).read_text(encoding="utf-8"))
    mpi_data = json.loads((res_dir / args.mpi).read_text(encoding="utf-8"))

    checks = [
        ("total_points", serial_data["total_points"] == mpi_data["total_points"]),
        ("seed", serial_data["seed"] == mpi_data["seed"]),
        ("block_size", serial_data["block_size"] == mpi_data["block_size"]),
        ("total_inside", serial_data["total_inside"] == mpi_data["total_inside"]),
        ("estimated_pi", serial_data["estimated_pi"] == mpi_data["estimated_pi"]),
    ]

    pi_diff = abs(serial_data["estimated_pi"] - mpi_data["estimated_pi"])
    inside_diff = abs(serial_data["total_inside"] - mpi_data["total_inside"])

    print(f"Serial (1 proc) : inside={serial_data['total_inside']:,}, pi={serial_data['estimated_pi']:.12f}, time={serial_data['elapsed_sec']:.4f}s")
    print(f"MPI    ({mpi_data['processes']} procs): inside={mpi_data['total_inside']:,}, pi={mpi_data['estimated_pi']:.12f}, time={mpi_data['elapsed_sec']:.4f}s")
    print(f"Diffs           : inside_diff={inside_diff}, |pi_diff|={pi_diff:.3e}")

    failed = [name for name, ok in checks if not ok]
    if failed:
        print(f"FAIL: mismatch in {failed}")
        sys.exit(1)

    print("PASS: MPI output is bit-identical to the Serial Oracle.")


if __name__ == "__main__":
    main()
