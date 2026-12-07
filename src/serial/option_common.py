"""Shared European Call Option pricing helpers (Black-Scholes + Deterministic Monte Carlo)."""
import math
import numpy as np

# Canonical option parameters (standard benchmark contract)
DEFAULT_S0 = 100.0      # Spot price
DEFAULT_K = 105.0       # Strike price
DEFAULT_R = 0.05        # Risk-free rate (5%)
DEFAULT_SIGMA = 0.20    # Volatility (20%)
DEFAULT_T = 1.0         # Time to maturity (1 year)
DEFAULT_PATHS = 20_000_000
DEFAULT_BLOCK_SIZE = 250_000
DEFAULT_SEED = 42


def norm_cdf(x: float) -> float:
    """Standard normal cumulative distribution function."""
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def black_scholes_call(S0: float, K: float, r: float, sigma: float, T: float) -> float:
    """Exact analytical Black-Scholes price for a European call option."""
    if T <= 0.0:
        return max(S0 - K, 0.0)
    sqrt_t = math.sqrt(T)
    d1 = (math.log(S0 / K) + (r + 0.5 * sigma * sigma) * T) / (sigma * sqrt_t)
    d2 = d1 - sigma * sqrt_t
    return S0 * norm_cdf(d1) - K * math.exp(-r * T) * norm_cdf(d2)


def build_blocks(total_paths: int, block_size: int) -> list[tuple[int, int]]:
    """Split total_paths into deterministic (block_id, count) chunks."""
    blocks: list[tuple[int, int]] = []
    remaining = total_paths
    block_id = 0
    while remaining > 0:
        count = min(block_size, remaining)
        blocks.append((block_id, count))
        remaining -= count
        block_id += 1
    return blocks


def simulate_block(
    seed: int,
    block_id: int,
    count: int,
    S0: float,
    K: float,
    r: float,
    sigma: float,
    T: float,
) -> tuple[float, float]:
    """Simulate `count` GBM terminal prices and return (sum_payoff, sum_payoff_sq)."""
    rng = np.random.default_rng(np.random.SeedSequence([seed, block_id]))
    z = rng.standard_normal(count, dtype=np.float64)
    drift = (r - 0.5 * sigma * sigma) * T
    vol = sigma * math.sqrt(T)
    st = S0 * np.exp(drift + vol * z)
    payoff = np.maximum(st - K, 0.0)
    return float(np.sum(payoff)), float(np.sum(payoff * payoff))


def summarize_mc(
    sum_payoff: float,
    sum_payoff_sq: float,
    total_paths: int,
    r: float,
    T: float,
) -> dict:
    """Compute discounted MC price, standard error, and 95% confidence interval."""
    disc = math.exp(-r * T)
    mean_payoff = sum_payoff / total_paths
    mean_sq = sum_payoff_sq / total_paths
    var_payoff = max(mean_sq - mean_payoff * mean_payoff, 0.0)
    mc_price = disc * mean_payoff
    se = disc * math.sqrt(var_payoff / total_paths)
    ci_low = mc_price - 1.96 * se
    ci_high = mc_price + 1.96 * se
    return {
        "mc_price": mc_price,
        "std_err": se,
        "ci_low": ci_low,
        "ci_high": ci_high,
    }
