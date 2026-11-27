#!/usr/bin/env bash
# One-command setup, cluster launch, and benchmark runner for Ubuntu Cloud VMs / Codespaces.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== [1/4] Checking Docker & Docker Compose ==="
if ! command -v docker >/dev/null 2>&1; then
    echo "Docker not found. Installing Docker..."
    curl -fsSL https://get.docker.com | sh
    sudo usermod -aG docker "$USER" || true
fi

docker --version
docker compose version

echo "=== [2/4] Building and starting 3-node MPI cluster ==="
cd "$SCRIPT_DIR/config"
docker compose up -d --build --wait
docker compose ps

echo "=== [3/4] Running cluster smoke test ==="
docker compose exec -T -u student -w /home/student/work node0 bash -lc \
    "mpirun --hostfile hostfile -n 6 hostname"

echo "=== [4/4] Running Serial Oracle + MPI Benchmark (100M points, 3 trials) ==="
docker compose exec -T -u student -w /home/student/work node0 bash -lc \
    "python3 benchmark.py --points 100000000 --trials 3"

echo "=== DONE! Results saved in $SCRIPT_DIR/results/ ==="
