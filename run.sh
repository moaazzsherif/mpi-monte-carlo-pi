#!/usr/bin/env bash
# Unified entrypoint: bash run.sh [up|smoke|run|test|bench|web|down]
set -euo pipefail

CMD="${1:-run}"

case "$CMD" in
  up)
    docker compose up -d --build --wait
    docker compose ps
    ;;
  smoke)
    docker compose exec -T -u student -w /home/student/project node0 bash -lc \
      "mpirun --hostfile src/distributed/hostfile -n 6 --map-by node hostname && mpirun --hostfile src/distributed/hostfile -n 12 hostname"
    ;;
  run)
    docker compose exec -T -u student -w /home/student/project node0 bash -lc "
      python3 src/serial/pi_serial.py --points 100000000 &&
      mpirun --hostfile src/distributed/hostfile -n 6 --map-by node python3 src/distributed/pi_mpi.py --points 100000000 &&
      python3 src/distributed/pi_ray.py --points 100000000 --workers 6
    "
    ;;
  test)
    docker compose exec -T -u student -w /home/student/project node0 \
      python3 tests/test_correctness.py
    ;;
  bench)
    docker compose exec -T -u student -w /home/student/project node0 \
      bash benchmarks/run_benchmarks.sh
    ;;
  web)
    echo "Starting Ask-the-Cluster Web Console at http://localhost:${SCX61_WEB_PORT:-18080} ..."
    docker compose exec -T -u student -w /home/student/project node0 \
      python3 src/web/server.py --port 18080
    ;;
  down)
    docker compose down
    ;;
  *)
    echo "Usage: bash run.sh {up|smoke|run|test|bench|web|down}"
    exit 1
    ;;
esac
