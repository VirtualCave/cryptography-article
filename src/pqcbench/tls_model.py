"""Modelo de bytes criptográficos de un handshake TLS 1.3 completo.

Cuenta solo el material criptográfico que cambia al pasar a PQC:

- cliente → servidor: el *key share* del cliente;
- servidor → cliente: su *key share*, 2 claves públicas de la cadena (hoja e
  intermedia; la raíz no se envía), 2 firmas de certificados, la firma del
  CertificateVerify y 2 SCT (marcas de tiempo firmadas por logs de Certificate
  Transparency, cuyo algoritmo elige el log, no la web).

No incluye nombres, extensiones, OCSP ni el *framing* de los certificados (en la
práctica, de 1 a 3 KB más). Tampoco modela HelloRetryRequest, compresión de
certificados, reanudación de sesión ni Merkle Tree Certificates. Es una estimación
a partir de los tamaños estándar, no una medida de red.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# (key share del cliente, key share del servidor) en bytes.
KEY_SHARES: dict[str, tuple[int, int]] = {
    "X25519": (32, 32),
    "X25519MLKEM768": (1216, 1120),  # ek ML-KEM-768 ‖ X25519 ; ct ML-KEM-768 ‖ X25519
    "ML-KEM-768": (1184, 1088),
    "ML-KEM-1024": (1568, 1568),
}

# (clave pública en SubjectPublicKeyInfo DER, firma) en bytes.
SIG_ALGS: dict[str, tuple[int, int]] = {
    "ECDSA P-256": (91, 72),  # firma DER: 70-72 B; se usa el máximo
    "RSA-2048": (294, 256),
    "Ed25519": (44, 64),
    "ML-DSA-44": (1334, 2420),
    "ML-DSA-65": (1974, 3309),
    "ML-DSA-87": (2614, 4627),
}

# Ventana de congestión inicial: 10 × MSS (RFC 6928); con timestamps TCP, MSS = 1448 B.
INITCWND_BYTES = 10 * 1448
# QUIC: antes de validar la dirección del cliente, el servidor no puede enviar más de
# 3 veces lo recibido (RFC 9000 §8.1). El primer datagrama del cliente mide ≥ 1200 B.
QUIC_MIN_DATAGRAM = 1200


@dataclass(frozen=True)
class TLSConfig:
    name: str
    kex: str
    chain_sig: str  # hoja, intermedia y raíz con el mismo algoritmo
    sct_sig: str  # algoritmo de los logs de Certificate Transparency
    family: str
    note: str = ""

    def components(self) -> dict[str, int]:
        _, server_share = KEY_SHARES[self.kex]
        pk, sig = SIG_ALGS[self.chain_sig]
        _, sct = SIG_ALGS[self.sct_sig]
        return {
            "key_share": server_share,
            "claves_publicas": 2 * pk,
            "firmas_certificados": 2 * sig,
            "certificate_verify": sig,
            "scts": 2 * sct,
        }

    def server_bytes(self) -> int:
        return sum(self.components().values())

    def client_bytes(self) -> int:
        return KEY_SHARES[self.kex][0]

    def fits_initcwnd(self) -> bool:
        return self.server_bytes() <= INITCWND_BYTES


def quic_amplification_limit(client_hello_bytes: int) -> int:
    """Bytes que el servidor QUIC puede enviar antes de validar al cliente (3× lo recibido)."""
    datagrams = max(1, math.ceil(client_hello_bytes / QUIC_MIN_DATAGRAM))
    return 3 * datagrams * QUIC_MIN_DATAGRAM


CONFIGS: tuple[TLSConfig, ...] = (
    TLSConfig("X25519 + ECDSA P-256", "X25519", "ECDSA P-256", "ECDSA P-256", "Clásica", "la web hasta 2024"),
    TLSConfig("X25519 + RSA-2048", "X25519", "RSA-2048", "ECDSA P-256", "Clásica"),
    TLSConfig(
        "X25519MLKEM768 + ECDSA P-256",
        "X25519MLKEM768",
        "ECDSA P-256",
        "ECDSA P-256",
        "Híbrida",
        "lo habitual hoy en navegadores",
    ),
    TLSConfig("ML-KEM-768 + ML-DSA-44", "ML-KEM-768", "ML-DSA-44", "ML-DSA-44", "Postcuántica"),
    TLSConfig(
        "ML-KEM-768 + ML-DSA-44 (SCT en ECDSA)",
        "ML-KEM-768",
        "ML-DSA-44",
        "ECDSA P-256",
        "Postcuántica",
        "si los logs de CT siguen en ECDSA",
    ),
    TLSConfig("ML-KEM-768 + ML-DSA-65", "ML-KEM-768", "ML-DSA-65", "ML-DSA-65", "Postcuántica"),
    TLSConfig("ML-KEM-1024 + ML-DSA-87", "ML-KEM-1024", "ML-DSA-87", "ML-DSA-87", "Postcuántica", "nivel máximo"),
)
