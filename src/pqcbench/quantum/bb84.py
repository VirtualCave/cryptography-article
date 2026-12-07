"""BB84 (Bennett y Brassard, 1984) simulado con Qiskit Aer, con espía y ruido de canal.

Parte cuántica, qubit a qubit:

- Alice elige al azar un bit y una base (Z = {|0⟩,|1⟩} o X = {|+⟩,|−⟩}) y prepara el estado.
- Eve (opcional) intercepta una fracción de los qubits: mide en una base al azar y
  reenvía lo que ha medido (ataque *intercept-resend*). Se modela con una medida a
  mitad de circuito.
- El canal añade ruido despolarizante de parámetro λ: error de bit = λ/2 en cualquier base.
- Bob mide en una base al azar.

Todo son puertas de Clifford y medidas, así que el simulador *stabilizer* de Aer lo
resuelve en tiempo polinómico y se pueden simular decenas de miles de qubits.

Parte clásica, por un canal autenticado:

1. Cribado de bases.
2. Estimación del QBER con una muestra que se publica y se descarta.
3. Corrección de errores con Cascade (paridades por bloques con retroceso).
4. Verificación con un hash de 64 bits.
5. Amplificación de privacidad con una matriz de Toeplitz.

La longitud final sigue el análisis de clave finita de Tomamichel et al. (2012),
simplificado:

    ℓ = n·[1 − h(e + μ)] − fuga_CE − log2(2 / (ε_sec² · ε_cor))

Si ℓ ≤ 0 se aborta: o Eve ha escuchado, o hay demasiado ruido.

Limitaciones: intercept-resend es el ataque más simple; no se modelan pérdidas del
canal, detectores ni estados señuelo. El canal clásico debe estar autenticado (por
ejemplo, con firmas postcuánticas o claves precompartidas).
"""

from __future__ import annotations

import hashlib
import math
import time
from dataclasses import asdict, dataclass

import numpy as np
from qiskit import ClassicalRegister, QuantumCircuit, QuantumRegister
from qiskit_aer.noise import depolarizing_error
from qiskit_aer.primitives import SamplerV2
from scipy.signal import fftconvolve

EPS_SEC = 1e-10
EPS_COR = 1e-15
VERIFY_BITS = 64


def h2(p: float) -> float:
    """Entropía binaria."""
    if p <= 0.0 or p >= 1.0:
        return 0.0
    return -p * math.log2(p) - (1 - p) * math.log2(1 - p)


def theoretical_qber(eve_fraction: float, depol: float) -> float:
    """QBER esperado: Eve provoca un 25 % de errores en lo que intercepta y el canal, λ/2."""
    e_eve = 0.25 * eve_fraction
    e_noise = depol / 2
    return e_eve + e_noise - 2 * e_eve * e_noise


def asymptotic_key_fraction(qber: float, f: float = 1.0) -> float:
    """Fracción de clave segura con infinitos bits (Shor–Preskill si f = 1)."""
    return max(0.0, 1.0 - h2(qber) - f * h2(qber))


def finite_key_mu(n: int, k: int, eps_sec: float = EPS_SEC) -> float:
    """Corrección estadística del error de fase por usar una muestra de k bits."""
    if n <= 0 or k <= 0:
        return 0.5
    return math.sqrt((n + k) / (n * k) * (k + 1) / k * math.log(2 / eps_sec))


def finite_key_fraction(qber: float, n: int, k: int, f: float = 1.2) -> float:
    """Estimación teórica de ℓ/n con clave finita (fuga de CE ≈ f·n·h(Q))."""
    mu = finite_key_mu(n, k)
    overhead = math.log2(2 / (EPS_SEC**2 * EPS_COR)) + VERIFY_BITS
    ell = n * (1 - h2(min(0.5, qber + mu))) - f * n * h2(qber) - overhead
    return max(0.0, ell / n) if n > 0 else 0.0


# --------------------------------------------------------------------------------------
# Transmisión cuántica
# --------------------------------------------------------------------------------------


@dataclass
class Transmission:
    alice_bits: np.ndarray
    alice_bases: np.ndarray
    bob_bases: np.ndarray
    bob_bits: np.ndarray
    eve_mask: np.ndarray
    seconds: float
    circuits: int


def build_circuits(
    alice_bits, alice_bases, bob_bases, eve_mask, eve_bases, depol: float, batch: int
) -> list[QuantumCircuit]:
    noise = depolarizing_error(depol, 1).to_instruction() if depol > 0 else None
    circuits = []
    n = len(alice_bits)
    for start in range(0, n, batch):
        stop = min(start + batch, n)
        m = stop - start
        q = QuantumRegister(m, "q")
        eve = ClassicalRegister(m, "eve")
        bob = ClassicalRegister(m, "bob")
        qc = QuantumCircuit(q, eve, bob)
        for j, i in enumerate(range(start, stop)):
            if alice_bits[i]:
                qc.x(j)
            if alice_bases[i]:
                qc.h(j)
            if eve_mask[i]:  # Eve mide en su base y reenvía el estado colapsado
                if eve_bases[i]:
                    qc.h(j)
                qc.measure(j, eve[j])
                if eve_bases[i]:
                    qc.h(j)
            if noise is not None:
                qc.append(noise, [j])
            if bob_bases[i]:
                qc.h(j)
        qc.measure(q, bob)
        circuits.append(qc)
    return circuits


def transmit(
    n_qubits: int, eve_fraction: float = 0.0, depol: float = 0.0, seed: int = 0, batch: int = 128
) -> Transmission:
    rng = np.random.default_rng(seed)
    alice_bits = rng.integers(0, 2, n_qubits, dtype=np.uint8)
    alice_bases = rng.integers(0, 2, n_qubits, dtype=np.uint8)
    bob_bases = rng.integers(0, 2, n_qubits, dtype=np.uint8)
    eve_mask = rng.random(n_qubits) < eve_fraction
    eve_bases = rng.integers(0, 2, n_qubits, dtype=np.uint8)

    t0 = time.perf_counter()
    circuits = build_circuits(alice_bits, alice_bases, bob_bases, eve_mask, eve_bases, depol, batch)
    sampler = SamplerV2(seed=seed, options={"backend_options": {"method": "stabilizer"}})
    result = sampler.run(circuits, shots=1).result()
    bob_bits = np.concatenate(
        [r.data.bob.to_bool_array(order="little")[0] for r in result]
    ).astype(np.uint8)
    return Transmission(
        alice_bits, alice_bases, bob_bases, bob_bits, eve_mask, time.perf_counter() - t0, len(circuits)
    )


# --------------------------------------------------------------------------------------
# Posprocesado clásico
# --------------------------------------------------------------------------------------


def _parity(bits: np.ndarray) -> int:
    return int(bits.sum() & 1)


def cascade(
    alice: np.ndarray,
    bob: np.ndarray,
    qber: float,
    rng: np.random.Generator,
    min_passes: int = 4,
    max_passes: int = 12,
) -> tuple[np.ndarray, int]:
    """Cascade (Brassard y Salvail, 1993): paridades por bloques con retroceso.

    En la pasada i la clave se baraja (salvo en la primera), se parte en bloques de
    k_i = k_1·2^i bits (k_1 ≈ 0,73/QBER) y Alice publica la paridad de cada bloque. En
    cada bloque con paridad distinta, una búsqueda binaria localiza y corrige un error.
    Corregir un bit cambia la paridad de los bloques que lo contienen en las demás
    pasadas, que pasan a tener un error localizable: es el «efecto cascada». Tras las
    pasadas mínimas se sigue hasta que dos pasadas seguidas no corrigen nada.

    Cada paridad publicada es un bit filtrado a Eve. Devuelve (clave de Bob corregida,
    bits filtrados).
    """
    n = len(alice)
    b = bob.astype(np.uint8).copy()
    k1 = max(4, int(0.73 / max(qber, 1e-3)))
    perms: list[np.ndarray] = []
    inverses: list[np.ndarray] = []
    sizes: list[int] = []
    a_par: list[np.ndarray] = []
    b_par: list[np.ndarray] = []
    leaked = 0

    def locate_error(p: int, blk: int) -> int:
        nonlocal leaked
        idx = perms[p][blk * sizes[p] : (blk + 1) * sizes[p]]
        lo, hi = 0, len(idx)
        while hi - lo > 1:
            mid = (lo + hi) // 2
            half = idx[lo:mid]
            leaked += 1  # Alice publica la paridad de la primera mitad
            if (int(alice[half].sum()) + int(b[half].sum())) & 1:
                hi = mid
            else:
                lo = mid
        return int(idx[lo])

    clean_passes = 0
    for i in range(max_passes):
        k = min(n, k1 * 2**i)
        perm = np.arange(n) if i == 0 else rng.permutation(n)
        inv = np.empty(n, dtype=np.int64)
        inv[perm] = np.arange(n)
        starts = np.arange(0, n, k)
        perms.append(perm)
        inverses.append(inv)
        sizes.append(k)
        a_par.append((np.add.reduceat(alice[perm].astype(np.int64), starts) & 1).astype(np.uint8))
        b_par.append((np.add.reduceat(b[perm].astype(np.int64), starts) & 1).astype(np.uint8))
        leaked += len(starts)

        odd = {(i, int(blk)) for blk in np.flatnonzero(a_par[i] != b_par[i])}
        corrections = 0
        while odd:
            p, blk = min(odd, key=lambda pb: sizes[pb[0]])  # primero el bloque más pequeño
            odd.discard((p, blk))
            j = locate_error(p, blk)
            b[j] ^= 1
            corrections += 1
            for q in range(len(perms)):  # retroceso: el bit está en un bloque de cada pasada
                bq = int(inverses[q][j] // sizes[q])
                b_par[q][bq] ^= 1
                if a_par[q][bq] != b_par[q][bq]:
                    odd.add((q, bq))
                else:
                    odd.discard((q, bq))
        clean_passes = clean_passes + 1 if corrections == 0 else 0
        if i + 1 >= min_passes and clean_passes >= 2:
            break
    return b, leaked


def _digest(bits: np.ndarray, salt: bytes) -> bytes:
    return hashlib.sha256(salt + np.packbits(bits).tobytes()).digest()[: VERIFY_BITS // 8]


def toeplitz_hash(bits: np.ndarray, out_len: int, seed_bits: np.ndarray) -> np.ndarray:
    """Producto por una matriz de Toeplitz binaria (out_len × n), calculado con FFT.

    ``seed_bits`` (n + out_len − 1 bits) define la matriz y es público.
    """
    n = len(bits)
    if len(seed_bits) != n + out_len - 1:
        raise ValueError("semilla de Toeplitz de longitud incorrecta")
    conv = fftconvolve(seed_bits.astype(float), bits.astype(float))
    return (np.rint(conv[n - 1 : n - 1 + out_len]).astype(np.int64) & 1).astype(np.uint8)


@dataclass
class BB84Result:
    n_qubits: int
    eve_fraction: float
    depol: float
    qber_theory: float
    n_sifted: int
    n_sample: int
    qber_sample: float
    qber_z: float
    qber_x: float
    n_key: int
    qber_key_true: float
    mu: float
    ec_leak_bits: int
    ec_efficiency: float
    final_bits: int
    aborted: bool
    reason: str
    keys_match: bool
    key_preview_hex: str
    quantum_s: float
    classical_s: float
    classical_bits_exchanged: int

    def as_dict(self) -> dict:
        return asdict(self)


def run_protocol(
    n_qubits: int,
    eve_fraction: float = 0.0,
    depol: float = 0.0,
    seed: int = 0,
    sample_fraction: float = 0.2,
    batch: int = 128,
) -> BB84Result:
    tx = transmit(n_qubits, eve_fraction, depol, seed, batch)
    t0 = time.perf_counter()
    rng = np.random.default_rng(seed + 1_000_003)  # aleatoriedad pública del canal clásico

    # 1. Cribado: se quedan los qubits medidos en la misma base.
    sifted = np.flatnonzero(tx.alice_bases == tx.bob_bases)
    # 2. Estimación de parámetros con una muestra aleatoria (se publica y se descarta).
    k = max(1, int(round(sample_fraction * len(sifted))))
    perm = rng.permutation(len(sifted))
    sample_idx = sifted[perm[:k]]
    key_idx = np.sort(sifted[perm[k:]])
    errors = tx.alice_bits[sample_idx] != tx.bob_bits[sample_idx]
    z = tx.alice_bases[sample_idx] == 0
    qber = float(errors.mean()) if k else 0.0
    qber_z = float(errors[z].mean()) if z.any() else 0.0
    qber_x = float(errors[~z].mean()) if (~z).any() else 0.0

    ka = tx.alice_bits[key_idx]
    kb = tx.bob_bits[key_idx]
    n = len(ka)
    qber_true = float((ka != kb).mean()) if n else 0.0
    # El error de fase se estima con la peor de las dos bases (conservador).
    e_phase = max(qber_z, qber_x)
    mu = finite_key_mu(n, k)
    classical_bits = 2 * n_qubits + 2 * k  # bases anunciadas + posiciones/valores de la muestra

    def finish(final: int, aborted: bool, reason: str, match: bool, preview: str, leak: int, eff: float):
        return BB84Result(
            n_qubits=n_qubits,
            eve_fraction=eve_fraction,
            depol=depol,
            qber_theory=theoretical_qber(eve_fraction, depol),
            n_sifted=int(len(sifted)),
            n_sample=int(k),
            qber_sample=qber,
            qber_z=qber_z,
            qber_x=qber_x,
            n_key=int(n),
            qber_key_true=qber_true,
            mu=mu,
            ec_leak_bits=int(leak),
            ec_efficiency=eff,
            final_bits=int(final),
            aborted=aborted,
            reason=reason,
            keys_match=match,
            key_preview_hex=preview,
            quantum_s=tx.seconds,
            classical_s=time.perf_counter() - t0,
            classical_bits_exchanged=int(classical_bits + leak + max(final, 0)),
        )

    overhead = math.log2(2 / (EPS_SEC**2 * EPS_COR))
    # Antes de corregir errores: ¿podría salir clave con una CE ideal (f = 1)?
    if n == 0 or n * (1 - h2(min(0.5, e_phase + mu))) - n * h2(qber) - overhead <= 0:
        return finish(0, True, "QBER demasiado alto: posible espía o canal muy ruidoso", False, "", 0, float("nan"))

    # 3. Corrección de errores.
    kb_corr, leak = cascade(ka, kb, qber, rng)
    leak += VERIFY_BITS
    # Eficiencia frente al límite de Shannon con el QBER real de la clave (sin la verificación).
    eff = (leak - VERIFY_BITS) / (n * h2(qber_true)) if qber_true > 0 else float("nan")
    # 4. Verificación con hash.
    salt = rng.bytes(16)
    if _digest(ka, salt) != _digest(kb_corr, salt):
        return finish(0, True, "La verificación falló: quedan errores tras la corrección", False, "", leak, eff)

    # 5. Amplificación de privacidad.
    ell = int(math.floor(n * (1 - h2(min(0.5, e_phase + mu))) - leak - overhead))
    if ell <= 0:
        return finish(0, True, "Sin clave segura tras descontar la fuga y la penalización finita", False, "", leak, eff)
    seed_bits = rng.integers(0, 2, n + ell - 1, dtype=np.uint8)
    final_a = toeplitz_hash(ka, ell, seed_bits)
    final_b = toeplitz_hash(kb_corr, ell, seed_bits)
    preview = np.packbits(final_a[:256]).tobytes().hex()
    classical_bits += len(seed_bits)
    return finish(ell, False, "", bool(np.array_equal(final_a, final_b)), preview, leak, eff)
