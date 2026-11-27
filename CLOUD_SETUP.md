# Cloud Deployment Guide (Bonus)

This guide runs the exact 3-node Docker + Open MPI cluster on a **remote cloud environment** (no pre-built images are pushed to Docker Hub, keeping build-time SSH keys private).

---

## Option A: GitHub Codespaces (Fastest, Free, No Credit Card)

1. Push the `mpi-monte-carlo-pi` repository to GitHub (`.gitignore` already excludes keys and temporary logs).
2. On GitHub, click **Code → Codespaces → Create codespace on main** (choose a 2-core or 4-core machine).
3. In the Codespace terminal, run:
   ```bash
   bash cloud_run.sh
   ```
4. Capture a screenshot of `docker compose ps`, `uname -a`, and the `benchmark.py` table as proof of cloud execution.

---

## Option B: Azure for Students / AWS EC2 / GCP (Ubuntu 22.04/24.04 VM)

1. Create an **Ubuntu Server** VM (e.g., Azure `Standard_B2s` or `D2s_v3` using Azure for Students — \$100 free credit, no credit card required).
2. SSH into the VM and clone your repo:
   ```bash
   git clone <YOUR_REPO_URL>
   cd mpi-monte-carlo-pi
   bash cloud_run.sh
   ```
3. Record the VM specs (`nproc`, `free -h`, `lsb_release -a`) along with the measured benchmark table from `results/scaling_results.csv`.
