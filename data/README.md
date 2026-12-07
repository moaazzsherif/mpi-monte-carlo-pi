# Data Generation & Offline Sample

This project uses **synthetic uniform random points** $(x, y) \in [0, 1)^2$ generated deterministically via `numpy.random.SeedSequence([seed, block_id])` in `src/serial/mc_common.py`.

- **No external dataset download is required** (0 MB on disk, reproducible on any machine).
- **Full benchmark workload:** `100,000,000` points (`200` blocks × `500,000` points, `seed=42`).
- **Offline sample (`data/sample/sample_config.json`):** `1,000,000` points (`10` blocks × `100,000` points) for instant offline verification.
