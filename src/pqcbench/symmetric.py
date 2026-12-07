"""Criptografía simétrica: el algoritmo de Grover solo obliga a duplicar la longitud de clave.

Se mide el rendimiento (MiB/s) de cifrado autenticado y funciones hash con
``cryptography`` (el mismo OpenSSL que el resto del benchmark).

Aviso: para medir se reutiliza un nonce fijo. Nunca lo hagas en producción:
reutilizar un nonce con AES-GCM rompe su seguridad.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM, ChaCha20Poly1305

SIZES = (16 * 1024, 1024 * 1024)


@dataclass(frozen=True)
class SymCase:
    name: str
    kind: str  # "AEAD" o "Hash"
    key_bits: int | None
    quantum_note: str
    factory: Callable[[bytes, np.random.Generator], Callable[[], object]]


def _aead(cls, key_len: int):
    def factory(data: bytes, rng: np.random.Generator):
        aead = cls(rng.bytes(key_len))
        nonce = bytes(12)  # nonce fijo SOLO para el benchmark
        buf = bytearray(len(data) + 16)

        def op():
            aead.encrypt_into(nonce, data, None, buf)

        return op

    return factory


def _hash(alg):
    def factory(data: bytes, rng: np.random.Generator):
        def op():
            h = hashes.Hash(alg())
            h.update(data)
            return h.finalize()

        return op

    return factory


CASES = (
    SymCase("AES-128-GCM", "AEAD", 128, "≈64 bits frente a Grover (teórico)", _aead(AESGCM, 16)),
    SymCase("AES-256-GCM", "AEAD", 256, "≈128 bits frente a Grover", _aead(AESGCM, 32)),
    SymCase("ChaCha20-Poly1305", "AEAD", 256, "≈128 bits frente a Grover", _aead(ChaCha20Poly1305, 32)),
    SymCase("SHA-256", "Hash", None, "colisiones: ≈128 bits", _hash(hashes.SHA256)),
    SymCase("SHA-384", "Hash", None, "colisiones: ≈192 bits", _hash(hashes.SHA384)),
    SymCase("SHA3-256", "Hash", None, "colisiones: ≈128 bits", _hash(hashes.SHA3_256)),
)


def make_op(case: SymCase, size: int, seed: int) -> Callable[[], object]:
    rng = np.random.default_rng(seed)
    return case.factory(rng.bytes(size), rng)
