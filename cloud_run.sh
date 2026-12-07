#!/usr/bin/env bash
# One-command setup, cluster launch, correctness test, and benchmark runner for Ubuntu Cloud VMs / Codespaces.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== [1/4] Checking Docker & Docker Compose ==="
if ! command -v docker >/dev/null 2>&1; then
    curl -fsSL https://get.docker.com | sh
    sudo usermod -aG docker "$USER" || true
fi

docker --version
docker compose version

echo "=== [2/4] Building and starting 3-node MPI + Ray cluster ==="
bash run.sh up

echo "=== [3/4] Running smoke test & correctness test ==="
bash run.sh smoke
bash run.sh test

echo "=== [4/4] Running Serial + MPI + Ray Benchmarks (100M points, 3 trials) ==="
bash run.sh bench

echo "=== DONE! Results saved in $SCRIPT_DIR/benchmarks/results.csv and docs/speedup.png ==="
