"""Algoritmo de Shor «compilado» en Qiskit y factorización clásica para comparar.

Pasos del algoritmo:

1. Elegir una base ``a`` coprima con N.
2. Estimación cuántica de fase (QPE) del operador U|y⟩ = |a·y mod N⟩ con t = 2n qubits
   de conteo (n = bits de N). Cada U^(2^k) controlado es una matriz de permutación densa
   de n+1 qubits, que Aer simula de forma nativa.
3. Fracciones continuas sobre el valor medido m ≈ s/r · 2^t → candidato al orden r.
4. Si r es par y a^(r/2) ≢ −1 (mod N), entonces mcd(a^(r/2) ± 1, N) son factores.

Sobre la honestidad del experimento. El oráculo se construye enumerando clásicamente
las 2ⁿ entradas: es un Shor «compilado» (Smolin, Smith y Vargo, *Nature* 2013). Sirve
para ver la mecánica de la QPE y el coste exponencial de *simular* un ordenador
cuántico, no para estimar recursos. Un circuito real para N de n bits usa unos 2n+3
qubits y O(n³) puertas (Beauregard, 2003). Las potencias que resultan ser la identidad
NO se eliminan, porque saber cuáles son equivale a conocer ya el orden r.
"""

from __future__ import annotations

import math
import random
import time
from fractions import Fraction

import numpy as np
from qiskit import QuantumCircuit, transpile
from qiskit.circuit.library import QFTGate, UnitaryGate
from qiskit_aer import AerSimulator

# --------------------------------------------------------------------------------------
# Parte cuántica
# --------------------------------------------------------------------------------------


def modmul_unitary(a: int, N: int, n: int) -> np.ndarray:
    """Matriz (n+1 qubits) de «multiplicar por a módulo N» controlada.

    Orden de qubits de Qiskit (little-endian): el qubit 0 es el control y los qubits
    1..n forman el registro y. Índice de la base = control + 2·y. Si el control vale 1
    e y < N, entonces y → a·y mod N; en el resto de casos, identidad.
    """
    dim = 2 ** (n + 1)
    U = np.zeros((dim, dim), dtype=complex)
    for y in range(2**n):
        for c in (0, 1):
            i = c + 2 * y
            j = (1 + 2 * ((a * y) % N)) if (c == 1 and y < N) else i
            U[j, i] = 1.0
    return U


def order_finding_circuit(a: int, N: int, t: int | None = None) -> QuantumCircuit:
    """Circuito de QPE para el orden de ``a`` módulo ``N`` (t qubits de conteo + n de trabajo)."""
    if math.gcd(a, N) != 1:
        raise ValueError("a debe ser coprimo con N")
    n = N.bit_length()
    t = t or 2 * n
    qc = QuantumCircuit(t + n, t, name=f"Shor N={N} a={a}")
    qc.h(range(t))
    qc.x(t)  # registro de trabajo = |1⟩
    work = list(range(t, t + n))
    for k in range(t):
        ak = pow(a, 2**k, N)
        qc.append(UnitaryGate(modmul_unitary(ak, N, n), label=f"×{ak} mod {N}"), [k, *work])
    qc.append(QFTGate(t).inverse(), range(t))
    qc.measure(range(t), range(t))
    return qc


def order_from_measurement(m: int, t: int, a: int, N: int, max_multiple: int = 4) -> int | None:
    """Orden r a partir de la medida m (fracciones continuas + múltiplos pequeños)."""
    if m == 0:
        return None
    r0 = Fraction(m, 2**t).limit_denominator(N).denominator
    for k in range(1, max_multiple + 1):
        r = k * r0
        if pow(a, r, N) == 1:
            return r
    return None


def factors_from_order(a: int, r: int, N: int) -> tuple[int, int] | None:
    if r % 2:
        return None
    x = pow(a, r // 2, N)
    if x == N - 1:
        return None
    for g in (math.gcd(x - 1, N), math.gcd(x + 1, N)):
        if 1 < g < N:
            return tuple(sorted((g, N // g)))  # type: ignore[return-value]
    return None


def simulator(seed: int, threads: int = 0) -> AerSimulator:
    return AerSimulator(method="statevector", seed_simulator=seed, max_parallel_threads=threads)


def run_order_finding(a: int, N: int, shots: int, seed: int, threads: int = 0) -> dict:
    """Simula la QPE y evalúa cuántos *shots* producen un factor no trivial."""
    n = N.bit_length()
    t = 2 * n
    t0 = time.perf_counter()
    qc = order_finding_circuit(a, N, t)
    t1 = time.perf_counter()
    sim = simulator(seed, threads)
    tqc = transpile(qc, sim, optimization_level=0)  # nivel 0: no se borran las identidades
    t2 = time.perf_counter()
    counts = sim.run(tqc, shots=shots).result().get_counts()
    t3 = time.perf_counter()

    successes = 0
    measured: dict[int, int] = {}
    for bitstring, c in counts.items():
        m = int(bitstring, 2)
        measured[m] = c
        r = order_from_measurement(m, t, a, N)
        if r is not None and factors_from_order(a, r, N) is not None:
            successes += c
    qubits = t + n
    return {
        "N": N,
        "a": a,
        "bits": n,
        "qubits": qubits,
        "counting_qubits": t,
        "statevector_bytes": 16 * 2**qubits,
        "shots": shots,
        "success_prob": successes / shots,
        "build_s": t1 - t0,
        "transpile_s": t2 - t1,
        "simulate_s": t3 - t2,
        "counts": measured,
    }


def valid_bases(N: int) -> list[int]:
    return [a for a in range(2, N - 1) if math.gcd(a, N) == 1]


def factor(N: int, shots: int = 256, seed: int = 0, max_attempts: int = 10) -> tuple[int, int] | None:
    """Factoriza N probando bases hasta que un *shot* revele los factores."""
    rng = np.random.default_rng(seed)
    bases = valid_bases(N)
    rng.shuffle(bases)
    for attempt, a in enumerate(bases[:max_attempts]):
        res = run_order_finding(a, N, shots=shots, seed=seed + attempt)
        for m, _ in sorted(res["counts"].items(), key=lambda kv: -kv[1]):
            r = order_from_measurement(m, res["counting_qubits"], a, N)
            if r is not None and (f := factors_from_order(a, r, N)):
                return f
    return None


def dense_multiplier_cost(N: int, a: int) -> dict:
    """CNOT y profundidad al sintetizar UN multiplicador controlado denso en puertas básicas.

    NO es una estimación de recursos de Shor: muestra cómo explota (≈4ⁿ) un oráculo
    construido como matriz densa.
    """
    n = N.bit_length()
    qc = QuantumCircuit(n + 1)
    qc.append(UnitaryGate(modmul_unitary(a % N, N, n)), range(n + 1))
    t0 = time.perf_counter()
    tqc = transpile(qc, basis_gates=["cx", "rz", "sx", "x"], optimization_level=1, seed_transpiler=0)
    ops = tqc.count_ops()
    return {
        "N": N,
        "bits": n,
        "qubits_multiplier": n + 1,
        "cx": int(ops.get("cx", 0)),
        "total_gates": int(sum(ops.values())),
        "depth": int(tqc.depth()),
        "synthesis_s": time.perf_counter() - t0,
    }


# --------------------------------------------------------------------------------------
# Parte clásica: generar semiprimos y factorizarlos
# --------------------------------------------------------------------------------------

_MR_BASES = (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)  # determinista para n < 3,3·10²⁴


def is_probable_prime(n: int) -> bool:
    if n < 2:
        return False
    for p in _MR_BASES:
        if n % p == 0:
            return n == p
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    for a in _MR_BASES:
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    return True


def random_prime(bits: int, rng: random.Random) -> int:
    if bits < 2:
        raise ValueError("bits ≥ 2")
    if bits == 2:
        return rng.choice([2, 3])
    while True:
        candidate = rng.getrandbits(bits) | (1 << (bits - 1)) | 1
        if is_probable_prime(candidate):
            return candidate


def semiprime(bits: int, rng: random.Random) -> tuple[int, int, int]:
    """Semiprimo N = p·q de exactamente ``bits`` bits con p ≠ q de tamaño parecido."""
    half = bits // 2
    while True:
        p = random_prime(half, rng)
        q = random_prime(bits - half, rng)
        N = p * q
        if p != q and N.bit_length() == bits:
            return N, min(p, q), max(p, q)


def trial_division(N: int) -> int:
    if N % 2 == 0:
        return 2
    i = 3
    limit = math.isqrt(N)
    while i <= limit:
        if N % i == 0:
            return i
        i += 2
    return N


def pollard_brent(N: int, seed: int = 0) -> int:
    """Rho de Pollard con la mejora de Brent (multiplica los mcd por lotes)."""
    if N % 2 == 0:
        return 2
    rng = random.Random(seed)
    while True:
        y = rng.randrange(1, N - 1)
        c = rng.randrange(1, N - 1)
        m, g, r, q = 128, 1, 1, 1
        x = ys = y
        while g == 1:
            x = y
            for _ in range(r):
                y = (y * y + c) % N
            k = 0
            while k < r and g == 1:
                ys = y
                for _ in range(min(m, r - k)):
                    y = (y * y + c) % N
                    q = q * abs(x - y) % N
                g = math.gcd(q, N)
                k += m
            r *= 2
        if g == N:
            g = 1
            while g == 1:
                ys = (ys * ys + c) % N
                g = math.gcd(abs(x - ys), N)
        if g != N:
            return g
