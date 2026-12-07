"""Medición de tiempos por lotes.

Cada muestra es la media de un *lote* de llamadas consecutivas que dura al menos
``min_batch_ns`` (1 ms por defecto). Así la resolución del reloj (unos 42 ns en Apple
Silicon) y el coste del propio bucle se vuelven despreciables. Durante la medición se
desactiva el recolector de basura de Python.

La cifra principal es la **media** por operación (tiempo total entre operaciones): es
la que determina el rendimiento y la que mide ``openssl speed``. La mediana, el IQR y
el p95 de las medias de lote se guardan como estadísticos robustos. Ojo: en
operaciones de duración aleatoria (firmar con ML-DSA, que repite intentos por
rechazo, o generar claves RSA, que busca primos al azar) la mediana queda por debajo
de la media.
"""

from __future__ import annotations

import gc
import math
import time
from dataclasses import dataclass
from typing import Callable

import numpy as np


@dataclass(frozen=True)
class Budget:
    """Presupuesto de medición de una operación en una pasada."""

    target_s: float = 0.25  # tiempo objetivo de medición
    min_samples: int = 10  # lotes mínimos aunque se supere target_s
    max_samples: int = 5000
    warmup_s: float = 0.02
    min_batch_ns: int = 1_000_000  # cada lote dura al menos 1 ms
    max_time_s: float = 60.0  # tope duro (keygen RSA-3072 puede tardar cientos de ms)


@dataclass
class Timing:
    """Resultado de :func:`measure`: medias por operación de cada lote, en ns."""

    samples_ns: list[float]
    batch_size: int

    @property
    def n_ops(self) -> int:
        return len(self.samples_ns) * self.batch_size

    def stats(self) -> dict[str, float]:
        return summarize(self.samples_ns, self.batch_size)


def summarize(samples_ns: list[float] | np.ndarray, batch_size: int = 1) -> dict[str, float]:
    """Estadísticos robustos (en µs) de una lista de medias de lote (en ns)."""
    a = np.asarray(samples_ns, dtype=float) / 1000.0
    if a.size == 0:
        raise ValueError("no hay muestras")
    q1, med, q3, p95 = np.percentile(a, [25, 50, 75, 95])
    return {
        "median_us": float(med),
        "q1_us": float(q1),
        "q3_us": float(q3),
        "iqr_us": float(q3 - q1),
        "p95_us": float(p95),
        "mean_us": float(a.mean()),
        "min_us": float(a.min()),
        "ops_per_s": float(1e6 / a.mean()) if a.mean() > 0 else float("inf"),
        "n_samples": int(a.size),
        "batch_size": int(batch_size),
    }


def measure(fn: Callable[[], object], budget: Budget | None = None) -> Timing:
    """Mide ``fn`` (sin argumentos) por lotes y devuelve las medias de cada lote.

    1. Calentamiento durante ``warmup_s`` (o una sola llamada si es muy lenta), que
       además estima el coste por llamada.
    2. Tamaño de lote = llamadas necesarias para superar ``min_batch_ns``.
    3. Se miden lotes hasta cumplir ``target_s`` y ``min_samples`` (o el tope duro).
    """
    b = budget or Budget()
    clock = time.perf_counter_ns

    start = clock()
    calls = 0
    while True:
        fn()
        calls += 1
        elapsed = clock() - start
        if elapsed >= b.warmup_s * 1e9:
            break
    per_call_ns = max(elapsed / calls, 1.0)
    batch = max(1, math.ceil(b.min_batch_ns / per_call_ns))

    samples: list[float] = []
    gc_was_enabled = gc.isenabled()
    gc.disable()
    try:
        t_start = clock()
        deadline = t_start + b.target_s * 1e9
        hard_limit = t_start + b.max_time_s * 1e9
        while len(samples) < b.max_samples:
            t0 = clock()
            for _ in range(batch):
                fn()
            t1 = clock()
            samples.append((t1 - t0) / batch)
            if len(samples) >= b.min_samples and t1 >= deadline:
                break
            if t1 >= hard_limit and len(samples) >= 3:
                break
    finally:
        if gc_was_enabled:
            gc.enable()
    return Timing(samples, batch)


def pooled_mean_us(timings: list[Timing]) -> float:
    """Media por operación (µs) de varias mediciones, ponderando por el tamaño de lote."""
    total = sum(float(np.sum(t.samples_ns)) * t.batch_size for t in timings)
    ops = sum(len(t.samples_ns) * t.batch_size for t in timings)
    return total / ops / 1000.0


def spread(values: list[float]) -> float:
    """Dispersión relativa (máx − mín) / mediana; sirve para comparar pasadas."""
    a = np.asarray(values, dtype=float)
    if a.size < 2:
        return 0.0
    med = float(np.median(a))
    return float((a.max() - a.min()) / med) if med > 0 else 0.0
