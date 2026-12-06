*Scaling Benchmarks & Performance Analysis (benchmark.py)*

Author: Mostafa Akram
Role: Execution timing, speedup/efficiency metrics, visualization

1. Methodology
work/benchmark.py runs 100,000,000 points (3 trials per configuration) across Serial and MPI (n = 1, 2, 3, 4, 6). Every MPI run is validated against the Serial Oracle (PASS on all configurations). Outputs: results/scaling_results.csv and results/scaling_chart.png.

2. Metrics
- Speedup(n) = T_serial / T_parallel(n)
- Efficiency(n) = [Speedup(n) / n] × 100%

3. Observed Scaling
- Local multi-core: 2.0280 s serial → 0.5153 s at n = 6, i.e. 3.94× speedup at 65.6% efficiency.
- Cloud (2-vCPU Azure/Codespaces VM): speedup peaks at n = 2 (1.16×; 1.9662 s vs 2.2886 s), then plateaus for n ≥ 3 due to CPU contention and context switching across the two virtual cores.
