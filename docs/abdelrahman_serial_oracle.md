Monte Carlo Math & Serial Oracle (mc_common.py & pi_serial.py)

Author: Abdelrahman (Abdelrahman31-dot)
Role: Mathematical Model, Deterministic Block RNG & Serial Oracle

1. Mathematical Model

We estimate 
𝜋
π by uniformly sampling points 
(
𝑥
,
𝑦
)
∈
[
0
,
1
)
2
(x,y)∈[0,1)
2
 inside a unit square containing a quarter-circle of radius 
1
1:

Area
quarter circle
Area
square
=
𝜋
/
4
1
⟹
𝜋
≈
4
×
Inside Points
Total Points
Area
square
	​

Area
quarter circle
	​

	​

=
1
π/4
	​

⟹π≈4×
Total Points
Inside Points
	​


A point 
(
𝑥
,
𝑦
)
(x,y) lies inside the quarter-circle if 
𝑥
2
+
𝑦
2
≤
1.0
x
2
+y
2
≤1.0.

2. Deterministic Block RNG (work/mc_common.py)
total_points (100,000,000) is split into fixed-size blocks (BLOCK_SIZE = 500,000, 200 blocks total), handling any remainder points in the final block.
Each block b is seeded deterministically via np.random.SeedSequence([seed, b]).
Why this matters: Whether executed sequentially on 1 process or in parallel across 
𝑛
n MPI processes, every block produces the exact same random points, guaranteeing bit-identical results against the Serial Oracle.
3. Serial Oracle (work/pi_serial.py)

Runs all 200 blocks sequentially on a single process as the ground-truth baseline:

Total Points: 100,000,000
Inside Points: 78,540,442
Estimated 
𝜋
π: 3.141617680000 (|error| = 2.503e-05)
Serial Mean Time: 2.0280s (local) / 2.2886s (Cloud 2-vCPU)
