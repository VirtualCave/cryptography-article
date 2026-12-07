"""Suites de benchmark: ejecutan las mediciones y guardan los resultados en ``results/``.

Cada suite escribe sus CSV y anota su ejecución en ``results/runs.json``. Las figuras,
las tablas y el resumen los genera :mod:`pqcbench.report` a partir de esos ficheros,
así que se pueden regenerar sin volver a medir.
"""

from __future__ import annotations

import datetime as dt
import json
import multiprocessing as mp
import random
import resource
import sys
import time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from pqcbench import env, harness, openssl_speed, symmetric, tls_model
from pqcbench.schemes import KEM, Signature, all_kems, all_signatures

MSG = bytes(range(128))  # mensaje de 128 bytes que se firma en el benchmark
HIST_BASES = {15: 7, 21: 2}  # bases de los histogramas de Shor (r = 4 y r = 6)


@dataclass(frozen=True)
class Profile:
    """Parámetros de una ejecución (rápida o completa)."""

    name: str
    passes: int
    budget: harness.Budget
    rsa_keygen_budget: harness.Budget
    sym_budget: harness.Budget
    openssl_algorithms: tuple[str, ...]
    openssl_seconds: int
    shor_targets: tuple[tuple[int, int], ...]  # (N, bases a probar; 0 = todas)
    shor_shots: int
    shor_hist_shots: int
    shor_guard_s: float  # no se simula un N si la previsión de tiempo supera esto
    shor_gate_N: tuple[int, ...]
    factoring_bits: tuple[int, ...]
    factoring_trials: int
    trial_division_max_bits: int
    bb84_qubits: int
    bb84_eve: tuple[float, ...]
    bb84_depol: tuple[float, ...]
    bb84_lengths: tuple[int, ...]
    bb84_length_depol: float
    bb84_seeds: int


QUICK = Profile(
    name="quick",
    passes=1,
    budget=harness.Budget(target_s=0.1, min_samples=10, max_samples=2000),
    rsa_keygen_budget=harness.Budget(target_s=0.1, min_samples=10, max_samples=2000),
    sym_budget=harness.Budget(target_s=0.1, min_samples=10, max_samples=2000),
    openssl_algorithms=openssl_speed.QUICK_ALGORITHMS,
    openssl_seconds=1,
    shor_targets=((15, 0), (21, 0), (35, 2)),
    shor_shots=1024,
    shor_hist_shots=4096,
    shor_guard_s=30.0,
    shor_gate_N=(15, 21),
    factoring_bits=(12, 16, 20, 24, 32, 40, 48),
    factoring_trials=3,
    trial_division_max_bits=40,
    bb84_qubits=8000,
    bb84_eve=(0.0, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0),
    bb84_depol=(0.0, 0.02, 0.04, 0.06, 0.08, 0.12, 0.16, 0.24),
    bb84_lengths=(2000, 4000, 8000, 16000, 32000),
    bb84_length_depol=0.02,
    bb84_seeds=1,
)

FULL = Profile(
    name="full",
    passes=3,
    budget=harness.Budget(target_s=0.25, min_samples=10, max_samples=5000),
    rsa_keygen_budget=harness.Budget(target_s=0.25, min_samples=30, max_samples=5000),
    sym_budget=harness.Budget(target_s=0.25, min_samples=10, max_samples=5000),
    openssl_algorithms=openssl_speed.FULL_ALGORITHMS,
    openssl_seconds=2,
    shor_targets=(
        (15, 0),
        (21, 0),
        (33, 3),
        (35, 3),
        (39, 3),
        (51, 3),
        (55, 3),
        (57, 3),
        (65, 2),
        (77, 2),
        (91, 2),
        (119, 2),
        (143, 1),
    ),
    shor_shots=1024,
    shor_hist_shots=8192,
    shor_guard_s=240.0,
    shor_gate_N=(15, 21, 33, 65, 143),
    factoring_bits=(12, 16, 20, 24, 28, 32, 40, 48, 56, 64, 72, 80),
    factoring_trials=5,
    trial_division_max_bits=48,
    bb84_qubits=50000,
    bb84_eve=(0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0),
    bb84_depol=(0.0, 0.02, 0.04, 0.06, 0.08, 0.10, 0.12, 0.14, 0.16, 0.18, 0.20, 0.22, 0.24),
    bb84_lengths=(2000, 4000, 8000, 16000, 32000, 64000, 128000),
    bb84_length_depol=0.02,
    bb84_seeds=3,
)

PROFILES = {"quick": QUICK, "full": FULL}


def log(msg: str) -> None:
    print(msg, flush=True)


def _now() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def record_run(out: Path, suite: str, profile: Profile, seed: int, started: str, seconds: float, **extra) -> None:
    """Anota una ejecución de suite en ``runs.json`` (se conserva lo de otras suites)."""
    path = out / "runs.json"
    runs = json.loads(path.read_text()) if path.exists() else {}
    runs[suite] = {
        "mode": profile.name,
        "seed": seed,
        "started": started,
        "duration_s": round(seconds, 1),
        "source_sha256": env.source_hash(),
        **extra,
    }
    path.write_text(json.dumps(runs, indent=2, ensure_ascii=False) + "\n")


def _fmt_us(us: float) -> str:
    return f"{us / 1000:.2f} ms" if us >= 1000 else f"{us:.2f} µs"


# --------------------------------------------------------------------------------------
# Sonda de deriva: X25519 nativo al principio y al final
# --------------------------------------------------------------------------------------


def drift_probe() -> dict:
    """Operaciones/s de X25519; si no hay OpenSSL ≥ 3.5, se mide con ``cryptography``."""
    native = openssl_speed.reference_x25519()
    if native is not None:
        return {"source": "openssl speed ecdhx25519", "ops_per_s": native}
    from cryptography.hazmat.primitives.asymmetric import x25519

    sk = x25519.X25519PrivateKey.generate()
    peer = x25519.X25519PrivateKey.generate().public_key()
    t = harness.measure(lambda: sk.exchange(peer), harness.Budget(target_s=0.5))
    return {"source": "cryptography X25519.exchange", "ops_per_s": t.stats()["ops_per_s"]}


# --------------------------------------------------------------------------------------
# Asimétrica: KEM y firmas
# --------------------------------------------------------------------------------------


def _kem_ops(kem: KEM) -> list[tuple[str, Callable[[], object]]]:
    sk, pk = kem.keygen()
    ss, ct = kem.encaps(pk)
    if kem.decaps(sk, ct) != ss:
        raise AssertionError(f"{kem.name}: el secreto no coincide")
    return [("keygen", kem.keygen), ("encaps", lambda: kem.encaps(pk)), ("decaps", lambda: kem.decaps(sk, ct))]


def _sig_ops(sig: Signature) -> list[tuple[str, Callable[[], object]]]:
    sk, pk = sig.keygen()
    s = sig.sign(sk, MSG)
    if not sig.verify(pk, MSG, s):
        raise AssertionError(f"{sig.name}: la firma no verifica")
    return [("keygen", sig.keygen), ("sign", lambda: sig.sign(sk, MSG)), ("verify", lambda: sig.verify(pk, MSG, s))]


def run_asymmetric(profile: Profile, seed: int, out: Path) -> pd.DataFrame:
    started, t0 = _now(), time.perf_counter()
    meta: dict[tuple[str, str], dict] = {}
    samples: dict[tuple[str, str, str], list[tuple[int, harness.Timing]]] = defaultdict(list)
    for p in range(profile.passes):
        tasks = []
        for kem in all_kems():
            for op, fn in _kem_ops(kem):
                tasks.append(("kem", kem, op, fn))
        for sig in all_signatures():
            for op, fn in _sig_ops(sig):
                tasks.append(("sig", sig, op, fn))
        order = np.random.default_rng(seed + p).permutation(len(tasks))
        log(f"  Pasada {p + 1}/{profile.passes}: {len(tasks)} operaciones en orden aleatorio")
        for i, idx in enumerate(order, 1):
            kind, scheme, op, fn = tasks[idx]
            slow = op == "keygen" and scheme.name.startswith("RSA")
            timing = harness.measure(fn, profile.rsa_keygen_budget if slow else profile.budget)
            samples[(kind, scheme.name, op)].append((p, timing))
            meta[(kind, scheme.name)] = {
                "family": scheme.family,
                "security": scheme.security,
                "quantum_safe": scheme.quantum_safe,
            }
            log(f"    [{i:>2}/{len(tasks)}] {scheme.name} · {op}: {_fmt_us(harness.pooled_mean_us([timing]))}")

    rows, raw = [], []
    for (kind, name, op), runs in samples.items():
        timings = [t for _, t in runs]
        stats = harness.summarize(np.concatenate([np.asarray(t.samples_ns) for t in timings]))
        mean = harness.pooled_mean_us(timings)
        per_pass = [harness.pooled_mean_us([t]) for t in timings]
        rows.append(
            {
                "kind": kind,
                "scheme": name,
                "op": op,
                **meta[(kind, name)],
                **{k: v for k, v in stats.items() if k not in ("batch_size", "mean_us", "ops_per_s")},
                "mean_us": mean,
                "ops_per_s": 1e6 / mean,
                "batch_sizes": ";".join(str(t.batch_size) for t in timings),
                "passes": len(runs),
                "pass_means_us": ";".join(f"{v:.4f}" for v in per_pass),
                "pass_spread": harness.spread(per_pass),
            }
        )
        for p, t in runs:
            raw.extend((kind, name, op, p, t.batch_size, float(v)) for v in t.samples_ns)
    df = pd.DataFrame(rows).sort_values(["kind", "scheme", "op"]).reset_index(drop=True)
    df.to_csv(out / "asymmetric.csv", index=False)
    (out / "raw").mkdir(exist_ok=True)
    pd.DataFrame(raw, columns=["kind", "scheme", "op", "pass", "batch_size", "ns_per_op"]).to_csv(
        out / "raw" / "asymmetric_samples.csv.gz",
        index=False,
        float_format="%.1f",
        compression={"method": "gzip", "mtime": 0},
    )

    sizes = []
    for kem in all_kems():
        s = kem.sizes()
        sizes.append(
            {
                "kind": "kem",
                "scheme": kem.name,
                "family": kem.family,
                "pk": s["pk"],
                "ct_or_sig": s["ct"],
                "ss": s["ss"],
                "sk_stored": s["sk"],
                "sk_expanded": getattr(kem, "expanded_sk", None),
            }
        )
    for sig in all_signatures():
        s = sig.sizes(MSG)
        sizes.append(
            {
                "kind": "sig",
                "scheme": sig.name,
                "family": sig.family,
                "pk": s["pk"],
                "ct_or_sig": s["sig"],
                "ss": None,
                "sk_stored": s["sk"],
                "sk_expanded": getattr(sig, "expanded_sk", None),
            }
        )
    pd.DataFrame(sizes).to_csv(out / "sizes.csv", index=False)
    record_run(out, "asym", profile, seed, started, time.perf_counter() - t0, message_bytes=len(MSG))
    return df


# --------------------------------------------------------------------------------------
# Simétrica
# --------------------------------------------------------------------------------------


def run_symmetric(profile: Profile, seed: int, out: Path) -> pd.DataFrame:
    started, t0 = _now(), time.perf_counter()
    samples: dict[tuple[str, int], list[harness.Timing]] = defaultdict(list)
    for p in range(profile.passes):
        tasks = [(case, size) for case in symmetric.CASES for size in symmetric.SIZES]
        order = np.random.default_rng(seed + 100 + p).permutation(len(tasks))
        for idx in order:
            case, size = tasks[idx]
            timing = harness.measure(symmetric.make_op(case, size, seed), profile.sym_budget)
            samples[(case.name, size)].append(timing)
            gbps = size / (harness.pooled_mean_us([timing]) * 1e3)
            log(f"    {case.name} · {size // 1024} KiB: {gbps:.2f} GB/s")
    rows = []
    by_name = {c.name: c for c in symmetric.CASES}
    for (name, size), runs in samples.items():
        case = by_name[name]
        stats = harness.summarize(np.concatenate([np.asarray(t.samples_ns) for t in runs]))
        mean = harness.pooled_mean_us(runs)
        per_pass = [size / (harness.pooled_mean_us([t]) * 1e3) for t in runs]
        rows.append(
            {
                "algorithm": name,
                "kind": case.kind,
                "key_bits": case.key_bits,
                "quantum_note": case.quantum_note,
                "size_bytes": size,
                **{k: v for k, v in stats.items() if k not in ("batch_size", "ops_per_s", "mean_us")},
                "mean_us": mean,
                "gb_per_s": size / (mean * 1e3),
                "pass_spread": harness.spread(per_pass),
            }
        )
    df = pd.DataFrame(rows).sort_values(["kind", "algorithm", "size_bytes"]).reset_index(drop=True)
    df.to_csv(out / "symmetric.csv", index=False)
    record_run(out, "sym", profile, seed, started, time.perf_counter() - t0)
    return df


# --------------------------------------------------------------------------------------
# TLS (modelo de bytes, sin medición)
# --------------------------------------------------------------------------------------


def run_tls(profile: Profile, seed: int, out: Path) -> pd.DataFrame:
    started, t0 = _now(), time.perf_counter()
    rows = []
    for cfg in tls_model.CONFIGS:
        comp = cfg.components()
        rows.append(
            {
                "config": cfg.name,
                "family": cfg.family,
                "kex": cfg.kex,
                "chain_sig": cfg.chain_sig,
                "sct_sig": cfg.sct_sig,
                **comp,
                "server_bytes": cfg.server_bytes(),
                "client_key_share": cfg.client_bytes(),
                "initcwnd_bytes": tls_model.INITCWND_BYTES,
                "fits_initcwnd": cfg.fits_initcwnd(),
                "tcp_segments": -(-cfg.server_bytes() // 1448),
                "note": cfg.note,
            }
        )
    df = pd.DataFrame(rows)
    df.to_csv(out / "tls.csv", index=False)
    record_run(out, "tls", profile, seed, started, time.perf_counter() - t0)
    return df


# --------------------------------------------------------------------------------------
# OpenSSL nativo
# --------------------------------------------------------------------------------------


def run_openssl(profile: Profile, seed: int, out: Path) -> pd.DataFrame | None:
    started, t0 = _now(), time.perf_counter()
    found = openssl_speed.find_openssl()
    if not found:
        log(
            "  AVISO: no hay OpenSSL ≥ 3.5 con PQC; se omite `openssl speed`. "
            "Instálalo (p. ej. `brew install openssl@3`) o usa PQCBENCH_OPENSSL=/ruta/a/openssl."
        )
        return None
    log(f"  Usando {found[1]} ({found[0]})")
    res = openssl_speed.run(profile.openssl_algorithms, seconds=profile.openssl_seconds, binary=found[0])
    for alg, err in res["errors"].items():
        log(f"  AVISO: `openssl speed {alg}` no devolvió resultados: {err}")
    df = pd.DataFrame(res["rows"])
    df.to_csv(out / "openssl.csv", index=False)
    record_run(
        out,
        "openssl",
        profile,
        seed,
        started,
        time.perf_counter() - t0,
        binary=res["binary"],
        version=res["version"],
        seconds_per_op=profile.openssl_seconds,
        errors=res["errors"],
    )
    return df


# --------------------------------------------------------------------------------------
# Shor (cada N en su propio proceso, para medir su pico de memoria)
# --------------------------------------------------------------------------------------


def _peak_rss_bytes() -> int:
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return int(rss if sys.platform == "darwin" else rss * 1024)  # macOS: bytes; Linux: KiB


def _shor_child(N: int, bases: list[int], shots: int, hist_base: int | None, hist_shots: int, seed: int) -> dict:
    from pqcbench.quantum import shor

    baseline = _peak_rss_bytes()
    runs = []
    for i, a in enumerate(bases):
        r = shor.run_order_finding(a, N, shots=shots, seed=seed + i)
        r.pop("counts")
        runs.append(r)
    hist = None
    if hist_base is not None:
        h = shor.run_order_finding(hist_base, N, shots=hist_shots, seed=seed + 999)
        hist = {"a": hist_base, "t": h["counting_qubits"], "shots": hist_shots, "counts": h["counts"]}
    return {"runs": runs, "hist": hist, "baseline_rss_bytes": baseline, "peak_rss_bytes": _peak_rss_bytes()}


def _time_factoring(fn: Callable[[], int]) -> float:
    t = harness.measure(fn, harness.Budget(target_s=0.05, min_samples=1, warmup_s=0.0, max_samples=500))
    return float(np.median(t.samples_ns)) * 1e-9


def run_shor(profile: Profile, seed: int, out: Path) -> pd.DataFrame:
    from pqcbench.quantum import shor

    started, t0 = _now(), time.perf_counter()
    rng = random.Random(seed)
    runs, hist_rows, skipped = [], [], []
    per_bit_time: dict[int, float] = {}
    ctx = mp.get_context("spawn")
    for N, n_bases in profile.shor_targets:
        bits = N.bit_length()
        candidates = shor.valid_bases(N)
        bases = candidates if n_bases == 0 else sorted(rng.sample(candidates, min(n_bases, len(candidates))))
        prev = per_bit_time.get(bits - 1)
        if prev is not None:
            forecast = prev * 20 * (len(bases) + (1 if N in HIST_BASES else 0))
            if forecast > profile.shor_guard_s:
                log(f"  Se omite N={N}: la previsión ({forecast:.0f} s) supera el límite de {profile.shor_guard_s:.0f} s")
                skipped.append(N)
                continue
        with ProcessPoolExecutor(max_workers=1, mp_context=ctx, max_tasks_per_child=1) as pool:
            res = pool.submit(
                _shor_child, N, bases, profile.shor_shots, HIST_BASES.get(N), profile.shor_hist_shots, seed + N
            ).result()
        for r in res["runs"]:
            r["peak_rss_bytes"] = res["peak_rss_bytes"]
            r["baseline_rss_bytes"] = res["baseline_rss_bytes"]
            runs.append(r)
        sim = float(np.median([r["simulate_s"] for r in res["runs"]]))
        per_bit_time[bits] = max(per_bit_time.get(bits, 0.0), sim)
        succ = float(np.mean([r["success_prob"] for r in res["runs"]]))
        log(
            f"    N={N} ({bits} bits, {res['runs'][0]['qubits']} qubits): {len(bases)} {'base' if len(bases) == 1 else 'bases'}, "
            f"éxito medio {succ:.0%}, {sim:.2f} s/base, pico {res['peak_rss_bytes'] / 2**20:.0f} MiB"
        )
        if res["hist"]:
            h = res["hist"]
            a, t = h["a"], h["t"]
            for m, c in sorted(h["counts"].items()):
                r_found = shor.order_from_measurement(m, t, a, N)
                useful = r_found is not None and shor.factors_from_order(a, r_found, N) is not None
                hist_rows.append(
                    {
                        "N": N,
                        "a": a,
                        "t": t,
                        "m": m,
                        "count": c,
                        "probability": c / h["shots"],
                        "phase": m / 2**t,
                        "order_found": r_found,
                        "useful": useful,
                    }
                )
    df = pd.DataFrame(runs)
    df.to_csv(out / "shor_runs.csv", index=False)
    pd.DataFrame(hist_rows).to_csv(out / "shor_counts.csv", index=False)

    gates = []
    for N in profile.shor_gate_N:
        a = HIST_BASES.get(N, 2)
        g = shor.dense_multiplier_cost(N, a)
        g["a"] = a
        g["multipliers_in_circuit"] = 2 * g["bits"]
        gates.append(g)
        log(f"    Multiplicador denso N={N}: {g['cx']} CNOT, profundidad {g['depth']}")
    pd.DataFrame(gates).to_csv(out / "shor_gates.csv", index=False)

    # Factorización clásica: los mismos N que Shor y semiprimos aleatorios más grandes.
    frng = random.Random(seed + 7)
    targets: list[tuple[int, int, int, int]] = []
    for N, _ in profile.shor_targets:
        p = shor.trial_division(N)
        targets.append((N.bit_length(), N, p, N // p))
    for bits in profile.factoring_bits:
        for _ in range(profile.factoring_trials):
            targets.append((bits, *shor.semiprime(bits, frng)))
    fact = []
    for bits, N, p, q in targets:
        methods = [("Pollard–Brent", lambda N=N: shor.pollard_brent(N, seed))]
        if bits <= profile.trial_division_max_bits:
            methods.insert(0, ("División por tentativa", lambda N=N: shor.trial_division(N)))
        for method, fn in methods:
            g = fn()
            if g in (1, N) or N % g:
                raise AssertionError(f"{method} no factorizó {N}")
            fact.append({"bits": bits, "N": str(N), "p": str(p), "q": str(q), "method": method, "seconds": _time_factoring(fn)})
    fdf = pd.DataFrame(fact)
    fdf.to_csv(out / "factoring.csv", index=False)
    for (bits, method), g in fdf.groupby(["bits", "method"]):
        if bits >= 12:
            log(f"    {bits} bits · {method}: {g['seconds'].median() * 1e3:.3f} ms")
    record_run(out, "shor", profile, seed, started, time.perf_counter() - t0, skipped_N=skipped)
    return df


# --------------------------------------------------------------------------------------
# BB84
# --------------------------------------------------------------------------------------


def run_bb84(profile: Profile, seed: int, out: Path) -> pd.DataFrame:
    from pqcbench.quantum import bb84

    started, t0 = _now(), time.perf_counter()
    sweeps = [
        ("eve", [(profile.bb84_qubits, e, 0.0) for e in profile.bb84_eve]),
        ("ruido", [(profile.bb84_qubits, 0.0, d) for d in profile.bb84_depol]),
        ("longitud", [(n, 0.0, profile.bb84_length_depol) for n in profile.bb84_lengths]),
    ]
    rows = []
    counter = 0
    for sweep, configs in sweeps:
        for n_qubits, eve, depol in configs:
            for s in range(profile.bb84_seeds):
                counter += 1
                run_seed = seed * 1000 + counter
                r = bb84.run_protocol(n_qubits, eve_fraction=eve, depol=depol, seed=run_seed)
                d = r.as_dict()
                d.pop("key_preview_hex")
                rows.append({"sweep": sweep, "seed": run_seed, **d})
                status = "aborta" if r.aborted else f"{r.final_bits} bits"
                log(
                    f"    {sweep}: {n_qubits} qubits, Eve {eve:.0%}, λ = {depol:.2f} → "
                    f"QBER {r.qber_sample:.2%}, {status} ({r.quantum_s + r.classical_s:.1f} s)"
                )
    df = pd.DataFrame(rows)
    df.to_csv(out / "bb84.csv", index=False)
    record_run(out, "bb84", profile, seed, started, time.perf_counter() - t0)
    return df


SUITES: dict[str, Callable[[Profile, int, Path], object]] = {
    "asym": run_asymmetric,
    "sym": run_symmetric,
    "tls": run_tls,
    "openssl": run_openssl,
    "shor": run_shor,
    "bb84": run_bb84,
}
TIMED_SUITES = {"asym", "sym", "openssl"}
