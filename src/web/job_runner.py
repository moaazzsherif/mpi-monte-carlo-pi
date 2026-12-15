"""Safe cluster job runner executing real MPI, Ray, Serial, and Option workloads."""
import csv
import json
import math
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent.parent
HOSTFILE = ROOT / "src" / "distributed" / "hostfile"
BENCH_DIR = ROOT / "benchmarks"
WEB_TMP_DIR = BENCH_DIR / "_web_tmp"

sys.path.insert(0, str(ROOT / "src" / "serial"))
import option_common as oc  # noqa: E402

_JOB_LOCK = threading.Lock()
_STATUS_LOCK = threading.Lock()
_STATUS_CACHE: dict[str, Any] = {"ts": 0.0, "online_hosts": set(), "probe_error": None}
STATUS_CACHE_TTL_SEC = 30.0

CLUSTER_NODES = ["node0", "node1", "node2", "node3", "node4", "node5"]


def _clamp_int(val: Any, default: int, lo: int, hi: int) -> int:
    try:
        return max(lo, min(hi, int(val)))
    except (TypeError, ValueError):
        return default


def _clamp_float(val: Any, default: float, lo: float, hi: float) -> float:
    try:
        parsed = float(val)
        if not math.isfinite(parsed):
            return default
        return max(lo, min(hi, parsed))
    except (TypeError, ValueError):
        return default


def _exec_cmd(cmd: list[str], timeout: int = 90) -> dict[str, Any]:
    """Run a subprocess from project root and capture stdout, stderr, and elapsed time."""
    t0 = time.perf_counter()
    proc = subprocess.run(
        cmd,
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    wall = time.perf_counter() - t0
    return {
        "cmd": " ".join(cmd),
        "returncode": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
        "wall_sec": round(wall, 4),
    }


def _parse_hostfile() -> list[dict[str, Any]]:
    """Read cluster nodes and configured MPI slots from hostfile."""
    if not HOSTFILE.exists():
        return [{"host": h, "slots": 2} for h in CLUSTER_NODES]
    entries = []
    for line in HOSTFILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        host = parts[0]
        slots = 1
        for token in parts[1:]:
            if token.startswith("slots="):
                slots = _clamp_int(token.split("=", 1)[1], 2, 1, 16)
        entries.append({"host": host, "slots": slots})
    return entries


def _rank_mapping(workers: int, map_by_node: bool = True) -> list[dict[str, Any]]:
    """Compute exact rank-to-node assignment matching Open MPI hostfile rules."""
    hosts = _parse_hostfile()
    if not hosts:
        return []
    mapping = []
    if map_by_node:
        for r in range(workers):
            h = hosts[r % len(hosts)]["host"]
            mapping.append({"rank": r, "host": h})
    else:
        slots_seq: list[str] = []
        for entry in hosts:
            slots_seq.extend([entry["host"]] * entry["slots"])
        for r in range(workers):
            h = slots_seq[r % len(slots_seq)]
            mapping.append({"rank": r, "host": h})
    return mapping


def _parse_tag_output(stdout: str) -> list[dict[str, str]]:
    """Extract [1,rank]<stdout>: lines from mpirun --tag-output."""
    lines = []
    pat = re.compile(r"^\[(\d+),(\d+)\]<([^>]+)>:(.*)$")
    for raw in stdout.splitlines():
        m = pat.match(raw.strip())
        if m:
            lines.append({"rank": int(m.group(2)), "stream": m.group(3), "text": m.group(4)})
        elif raw.strip():
            lines.append({"rank": -1, "stream": "stdout", "text": raw.strip()})
    return lines


def _read_csv_rows(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def get_cluster_status(probe: bool = True, force_refresh: bool = False) -> dict[str, Any]:
    """Return cluster topology, cached 30s MPI reachability across nodes, and saved benchmarks."""
    hostfile_entries = _parse_hostfile()
    total_slots = sum(e["slots"] for e in hostfile_entries)
    online_hosts: set[str] = set()
    probe_error = None
    probed = False
    cached = False
    probe_cmd = f"mpirun --hostfile src/distributed/hostfile -n {len(hostfile_entries)} --map-by node hostname"

    with _STATUS_LOCK:
        now = time.time()
        cache_valid = (now - float(_STATUS_CACHE["ts"])) < STATUS_CACHE_TTL_SEC and _STATUS_CACHE["ts"] > 0
        if cache_valid and not force_refresh:
            online_hosts = set(_STATUS_CACHE["online_hosts"])
            probe_error = _STATUS_CACHE["probe_error"]
            probed = True
            cached = True
        elif probe:
            probed = True
            try:
                res = _exec_cmd(
                    [
                        "mpirun", "--hostfile", "src/distributed/hostfile",
                        "-n", str(len(hostfile_entries)), "--map-by", "node", "hostname",
                    ],
                    timeout=15,
                )
                if res["returncode"] == 0:
                    online_hosts = {line.strip() for line in res["stdout"].splitlines() if line.strip()}
                else:
                    probe_error = res["stderr"].strip() or "mpirun probe failed"
            except Exception as exc:  # noqa: BLE001
                probe_error = str(exc)
            _STATUS_CACHE["ts"] = time.time()
            _STATUS_CACHE["online_hosts"] = set(online_hosts)
            _STATUS_CACHE["probe_error"] = probe_error

    nodes = []
    for idx, entry in enumerate(hostfile_entries):
        host = entry["host"]
        nodes.append({
            "name": host,
            "role": "Head / Master" if idx == 0 else "Worker",
            "slots": entry["slots"],
            "online": (host in online_hosts) if probed else None,
        })

    return {
        "cluster_name": "scx61-mc-pi",
        "network": "clusternet",
        "node_count": len(nodes),
        "total_slots": total_slots,
        "probed": probed,
        "cached": cached,
        "online_count": len(online_hosts) if probed else None,
        "healthy": (len(online_hosts) == len(nodes)) if probed else None,
        "probe_cmd": probe_cmd,
        "probe_error": probe_error,
        "nodes": nodes,
        "benchmarks": {
            "pi": _read_csv_rows(BENCH_DIR / "results.csv"),
            "option": _read_csv_rows(BENCH_DIR / "option_results.csv"),
        },
    }


def _tmp_json_path(prefix: str) -> Path:
    WEB_TMP_DIR.mkdir(parents=True, exist_ok=True)
    return WEB_TMP_DIR / f"{prefix}_{int(time.time() * 1000)}.json"


def _run_single_pi(mode: str, points: int, workers: int, seed: int, block_size: int) -> dict[str, Any]:
    """Execute one Pi mode (serial, mpi, ray) and load its JSON payload."""
    out_file = _tmp_json_path(f"pi_{mode}")
    try:
        if mode == "serial":
            cmd = [
                "python3", "src/serial/pi_serial.py",
                "--points", str(points), "--block-size", str(block_size),
                "--seed", str(seed), "--out", str(out_file),
            ]
        elif mode == "ray":
            cmd = [
                "python3", "src/distributed/pi_ray.py",
                "--points", str(points), "--block-size", str(block_size),
                "--seed", str(seed), "--workers", str(workers),
                "--out", str(out_file),
            ]
        else:
            cmd = [
                "mpirun", "--hostfile", "src/distributed/hostfile",
                "-n", str(workers), "--map-by", "node", "--tag-output",
                "python3", "src/distributed/pi_mpi.py",
                "--points", str(points), "--block-size", str(block_size),
                "--seed", str(seed), "--out", str(out_file),
            ]

        proc = _exec_cmd(cmd, timeout=120)
        if proc["returncode"] != 0:
            raise RuntimeError(proc["stderr"] or proc["stdout"] or f"{mode} exited {proc['returncode']}")
        payload = json.loads(out_file.read_text(encoding="utf-8"))
        return {
            "data": payload,
            "cmd": proc["cmd"],
            "stdout": proc["stdout"].strip(),
            "tagged_lines": _parse_tag_output(proc["stdout"]) if mode == "mpi" else [],
            "rank_map": _rank_mapping(workers, map_by_node=True) if mode == "mpi" else [],
        }
    finally:
        if out_file.exists():
            out_file.unlink()


def run_pi(
    mode: str = "mpi",
    points: int = 20_000_000,
    workers: int = 6,
    seed: int = 42,
    block_size: int = 500_000,
) -> dict[str, Any]:
    """Run Pi estimation in mpi, ray, serial, or compare (all three) mode."""
    pts = _clamp_int(points, 20_000_000, 10_000, 200_000_000)
    wrk = _clamp_int(workers, 6, 1, 12)
    sd = _clamp_int(seed, 42, 0, 999_999)
    bs = _clamp_int(block_size, 500_000, 1_000, 5_000_000)
    mode_norm = mode.lower().strip()
    if mode_norm not in {"mpi", "ray", "serial", "compare"}:
        mode_norm = "mpi"

    with _JOB_LOCK:
        if mode_norm == "compare":
            serial_res = _run_single_pi("serial", pts, 1, sd, bs)
            mpi_res = _run_single_pi("mpi", pts, wrk, sd, bs)
            ray_res = _run_single_pi("ray", pts, wrk, sd, bs)

            s_data, m_data, r_data = serial_res["data"], mpi_res["data"], ray_res["data"]
            exact_match = (
                s_data["total_inside"] == m_data["total_inside"] == r_data["total_inside"]
            )
            t_s = s_data["elapsed_sec"]
            return {
                "kind": "pi_compare",
                "points": pts,
                "workers": wrk,
                "seed": sd,
                "block_size": bs,
                "exact_match": exact_match,
                "results": {
                    "serial": {**s_data, "speedup": 1.0},
                    "mpi": {**m_data, "speedup": round(t_s / max(m_data["elapsed_sec"], 1e-6), 2)},
                    "ray": {**r_data, "speedup": round(t_s / max(r_data["elapsed_sec"], 1e-6), 2)},
                },
                "rank_map": mpi_res["rank_map"],
                "commands": [serial_res["cmd"], mpi_res["cmd"], ray_res["cmd"]],
                "stdout": "\n".join([serial_res["stdout"], mpi_res["stdout"], ray_res["stdout"]]),
            }

        res = _run_single_pi(mode_norm, pts, wrk, sd, bs)
        return {
            "kind": "pi_single",
            "mode": mode_norm,
            "points": pts,
            "workers": wrk if mode_norm != "serial" else 1,
            "seed": sd,
            "block_size": bs,
            "result": res["data"],
            "rank_map": res["rank_map"],
            "tagged_lines": res["tagged_lines"],
            "commands": [res["cmd"]],
            "stdout": res["stdout"],
        }


def run_option(
    S0: float = 100.0,
    K: float = 105.0,
    r: float = 0.05,
    sigma: float = 0.20,
    T: float = 1.0,
    paths: int = 20_000_000,
    options: int = 1,
    workers: int = 6,
    seed: int = 42,
    block_size: int = 250_000,
) -> dict[str, Any]:
    """Price European Call Options via MPI Monte Carlo and compare to analytical Black-Scholes."""
    s0 = _clamp_float(S0, 100.0, 1.0, 10_000.0)
    k = _clamp_float(K, 105.0, 1.0, 10_000.0)
    rate = _clamp_float(r, 0.05, 0.0, 0.5)
    vol = _clamp_float(sigma, 0.20, 0.01, 2.0)
    mat = _clamp_float(T, 1.0, 0.01, 10.0)
    n_paths = _clamp_int(paths, 20_000_000, 10_000, 50_000_000)
    n_opts = _clamp_int(options, 1, 1, 100)
    wrk = _clamp_int(workers, 6, 1, 12)
    sd = _clamp_int(seed, 42, 0, 999_999)
    bs = _clamp_int(block_size, 250_000, 1_000, 2_000_000)

    out_file = _tmp_json_path("option_mpi")
    cmd = [
        "mpirun", "--hostfile", "src/distributed/hostfile",
        "-n", str(wrk), "--map-by", "node", "--tag-output",
        "python3", "src/distributed/option_mpi.py",
        "--S0", str(s0), "--K", str(k), "--r", str(rate),
        "--sigma", str(vol), "--T", str(mat),
        "--paths", str(n_paths), "--block-size", str(bs),
        "--options", str(n_opts), "--seed", str(sd),
        "--out", str(out_file),
    ]

    with _JOB_LOCK:
        try:
            proc = _exec_cmd(cmd, timeout=120)
            if proc["returncode"] != 0:
                raise RuntimeError(proc["stderr"] or proc["stdout"] or "option_mpi.py failed")
            payload = json.loads(out_file.read_text(encoding="utf-8"))
        finally:
            if out_file.exists():
                out_file.unlink()

    return {
        "kind": "option",
        "params": {"S0": s0, "K": k, "r": rate, "sigma": vol, "T": mat},
        "result": payload,
        "rank_map": _rank_mapping(wrk, map_by_node=True),
        "tagged_lines": _parse_tag_output(proc["stdout"]),
        "commands": [proc["cmd"]],
        "stdout": proc["stdout"].strip(),
    }


def run_bug_lab(
    points: int = 10_000_000,
    workers: int = 6,
    seed: int = 42,
) -> dict[str, Any]:
    """Run buggy (duplicate seed + floor drop) vs fixed (SeedSequence + blocks) side-by-side."""
    pts = _clamp_int(points, 10_000_000, 100_000, 100_000_000)
    wrk = _clamp_int(workers, 6, 2, 12)
    sd = _clamp_int(seed, 42, 0, 999_999)

    bug_json = _tmp_json_path("bug_mpi")
    fix_json = _tmp_json_path("fix_mpi")
    ser_json = _tmp_json_path("ser_oracle")

    cmd_ser = [
        "python3", "src/serial/pi_serial.py",
        "--points", str(pts), "--block-size", "500000", "--seed", str(sd), "--out", str(ser_json),
    ]
    cmd_bug = [
        "mpirun", "--hostfile", "src/distributed/hostfile",
        "-n", str(wrk), "--map-by", "node", "--tag-output",
        "python3", "src/distributed/pi_mpi_buggy.py",
        "--points", str(pts), "--seed", str(sd), "--out", str(bug_json),
    ]
    cmd_fix = [
        "mpirun", "--hostfile", "src/distributed/hostfile",
        "-n", str(wrk), "--map-by", "node", "--tag-output",
        "python3", "src/distributed/pi_mpi.py",
        "--points", str(pts), "--block-size", "500000", "--seed", str(sd), "--out", str(fix_json),
    ]

    with _JOB_LOCK:
        try:
            p_ser = _exec_cmd(cmd_ser, timeout=90)
            p_bug = _exec_cmd(cmd_bug, timeout=90)
            p_fix = _exec_cmd(cmd_fix, timeout=90)
            for p in (p_ser, p_bug, p_fix):
                if p["returncode"] != 0:
                    raise RuntimeError(p["stderr"] or p["stdout"] or "Bug lab execution failed")
            ser_data = json.loads(ser_json.read_text(encoding="utf-8"))
            bug_data = json.loads(bug_json.read_text(encoding="utf-8"))
            fix_data = json.loads(fix_json.read_text(encoding="utf-8"))
        finally:
            for tmp in (bug_json, fix_json, ser_json):
                if tmp.exists():
                    tmp.unlink()

    bug_tags = _parse_tag_output(p_bug["stdout"])
    rank_lines = [t for t in bug_tags if "local_inside=" in t["text"]]
    dropped_points = pts - int(bug_data["total_points"])

    return {
        "kind": "bug_lab",
        "requested_points": pts,
        "workers": wrk,
        "seed": sd,
        "oracle": ser_data,
        "buggy": {
            "data": bug_data,
            "dropped_points": dropped_points,
            "inside_diff": int(bug_data["total_inside"]) - int(ser_data["total_inside"]),
            "rank_outputs": rank_lines,
            "stdout": p_bug["stdout"].strip(),
        },
        "fixed": {
            "data": fix_data,
            "dropped_points": pts - int(fix_data["total_points"]),
            "inside_diff": int(fix_data["total_inside"]) - int(ser_data["total_inside"]),
            "exact_oracle_match": int(fix_data["total_inside"]) == int(ser_data["total_inside"]),
            "stdout": p_fix["stdout"].strip(),
        },
        "rank_map": _rank_mapping(wrk, map_by_node=True),
        "commands": [p_ser["cmd"], p_bug["cmd"], p_fix["cmd"]],
    }


def run_correctness_test(workers: int = 6, points: int = 10_000_000) -> dict[str, Any]:
    """Execute tests/test_correctness.py against the cluster, scaled to the caller's plan."""
    wrk = _clamp_int(workers, 6, 1, 12)
    pts = _clamp_int(points, 10_000_000, 100_000, 10_000_000)
    cmd = [
        "python3", "tests/test_correctness.py",
        "--workers", str(wrk), "--points", str(pts),
        "--option-paths", str(min(20_000_000, pts * 2)),
    ]
    with _JOB_LOCK:
        proc = _exec_cmd(cmd, timeout=120)
    passed = proc["returncode"] == 0 and "PASS:" in proc["stdout"]
    return {
        "kind": "test",
        "workers": wrk,
        "passed": passed,
        "commands": [proc["cmd"]],
        "stdout": proc["stdout"].strip(),
        "stderr": proc["stderr"].strip(),
        "wall_sec": proc["wall_sec"],
    }


def run_risk_advisor(
    S0: float = 100.0,
    K: float = 105.0,
    r: float = 0.05,
    sigma: float = 0.20,
    T: float = 1.0,
    target: float | None = None,
    paths: int = 20_000_000,
    workers: int = 6,
    seed: int = 42,
    block_size: int = 250_000,
) -> dict[str, Any]:
    """Run distributed stock risk + option valuation via risk_mpi.py across MPI ranks."""
    s0 = _clamp_float(S0, 100.0, 1.0, 10_000.0)
    k = _clamp_float(K, 105.0, 1.0, 10_000.0)
    rate = _clamp_float(r, 0.05, 0.0, 0.5)
    vol = _clamp_float(sigma, 0.20, 0.01, 2.0)
    mat = _clamp_float(T, 1.0, 0.05, 10.0)
    tgt = _clamp_float(target, k, 1.0, 20_000.0) if target is not None else k
    n_paths = _clamp_int(paths, 20_000_000, 10_000, 100_000_000)
    wrk = _clamp_int(workers, 6, 1, 12)
    sd = _clamp_int(seed, 42, 0, 999_999)
    bs = _clamp_int(block_size, 250_000, 1_000, 2_000_000)

    out_file = _tmp_json_path("finora_risk")
    cmd = [
        "mpirun", "--hostfile", "src/distributed/hostfile",
        "-n", str(wrk), "--map-by", "node", "--tag-output",
        "python3", "src/web/risk_mpi.py",
        "--S0", str(s0), "--K", str(k), "--r", str(rate),
        "--sigma", str(vol), "--T", str(mat), "--target", str(tgt),
        "--paths", str(n_paths), "--block-size", str(bs), "--seed", str(sd),
        "--out", str(out_file),
    ]

    with _JOB_LOCK:
        try:
            proc = _exec_cmd(cmd, timeout=120)
            if proc["returncode"] != 0:
                raise RuntimeError(proc["stderr"] or proc["stdout"] or "risk_mpi.py failed")
            payload = json.loads(out_file.read_text(encoding="utf-8"))
        finally:
            if out_file.exists():
                out_file.unlink()

    return {
        "kind": "risk",
        "params": {"S0": s0, "K": k, "r": rate, "sigma": vol, "T": mat, "target": tgt},
        "result": payload,
        "rank_map": _rank_mapping(wrk, map_by_node=True),
        "tagged_lines": _parse_tag_output(proc["stdout"]),
        "commands": [proc["cmd"]],
        "stdout": proc["stdout"].strip(),
    }


def run_cutoff_sim(
    options: int = 25,
    paths_per_option: int = 1_000_000,
    cluster_workers: int = 6,
    sla_sec: float = 0.65,
    S0: float = 100.0,
    K: float = 105.0,
    r: float = 0.05,
    sigma: float = 0.20,
    T: float = 1.0,
) -> dict[str, Any]:
    """Compare single-server (1 rank) vs distributed cluster (N ranks) under a Market Cut-Off SLA."""
    n_opts = _clamp_int(options, 25, 1, 100)
    n_paths = _clamp_int(paths_per_option, 1_000_000, 100_000, 5_000_000)
    wrk = _clamp_int(cluster_workers, 6, 1, 12)
    sla = _clamp_float(sla_sec, 0.65, 0.05, 30.0)
    s0 = _clamp_float(S0, 100.0, 1.0, 10_000.0)
    k = _clamp_float(K, 105.0, 1.0, 10_000.0)
    rate = _clamp_float(r, 0.05, 0.0, 0.5)
    vol = _clamp_float(sigma, 0.20, 0.01, 2.0)
    mat = _clamp_float(T, 1.0, 0.05, 10.0)

    single_json = _tmp_json_path("cutoff_1")
    cluster_json = _tmp_json_path("cutoff_n")

    def _build_cmd(n: int, out_p: Path) -> list[str]:
        return [
            "mpirun", "--hostfile", "src/distributed/hostfile",
            "-n", str(n), "--map-by", "node", "--tag-output",
            "python3", "src/distributed/option_mpi.py",
            "--S0", str(s0), "--K", str(k), "--r", str(rate),
            "--sigma", str(vol), "--T", str(mat),
            "--options", str(n_opts), "--paths", str(n_paths),
            "--block-size", "250000", "--out", str(out_p),
        ]

    cmd1 = _build_cmd(1, single_json)
    cmdn = _build_cmd(wrk, cluster_json)

    with _JOB_LOCK:
        try:
            p1 = _exec_cmd(cmd1, timeout=120)
            if p1["returncode"] != 0:
                raise RuntimeError(p1["stderr"] or p1["stdout"] or "1-rank baseline failed")
            d1 = json.loads(single_json.read_text(encoding="utf-8"))

            if wrk == 1:
                pn = p1
                dn = d1
            else:
                pn = _exec_cmd(cmdn, timeout=120)
                if pn["returncode"] != 0:
                    raise RuntimeError(pn["stderr"] or pn["stdout"] or "Cluster cutoff run failed")
                dn = json.loads(cluster_json.read_text(encoding="utf-8"))
        finally:
            for f in (single_json, cluster_json):
                if f.exists():
                    f.unlink()

    t1 = float(d1["elapsed_sec"])
    tn = float(dn["elapsed_sec"])
    speedup = round(t1 / max(tn, 1e-6), 2)
    return {
        "kind": "cutoff",
        "options": n_opts,
        "paths_per_option": n_paths,
        "total_paths_simulated": n_opts * n_paths * (1 if wrk == 1 else 2),
        "sla_sec": sla,
        "workers": wrk,
        "single": {**d1, "beat_sla": t1 <= sla},
        "cluster": {**dn, "beat_sla": tn <= sla},
        "speedup": speedup,
        "rank_map": _rank_mapping(wrk, map_by_node=True),
        "commands": [p1["cmd"]] if wrk == 1 else [p1["cmd"], pn["cmd"]],
        "stdout": p1["stdout"].strip() if wrk == 1 else f"{p1['stdout'].strip()}\n{pn['stdout'].strip()}",
    }


def compute_analytical_option(S0: float, K: float, r: float, sigma: float, T: float) -> float:
    """Expose analytical Black-Scholes call price for quick preview."""
    return oc.black_scholes_call(S0, K, r, sigma, T)
