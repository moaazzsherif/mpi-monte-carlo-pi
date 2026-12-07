#!/usr/bin/env bash
# Generates/verifies the offline sample configuration (no external dataset needed).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$SCRIPT_DIR/sample"

cat > "$SCRIPT_DIR/sample/sample_config.json" <<'EOF'
{
  "total_points": 1000000,
  "block_size": 100000,
  "seed": 42,
  "description": "Offline 1M-point sample configuration for quick verification"
}
EOF

echo "Sample config ready at $SCRIPT_DIR/sample/sample_config.json"
