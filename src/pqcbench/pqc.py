"""Criptografía postcuántica estandarizada por el NIST (FIPS 203 y FIPS 204) e híbridos.

- ML-KEM (FIPS 203, antes Kyber): encapsulado de claves basado en retículos (Module-LWE).
- ML-DSA (FIPS 204, antes Dilithium): firmas basadas en retículos (Module-LWE/SIS).
- X25519MLKEM768: el intercambio híbrido que ya usan navegadores y servidores en TLS 1.3.
  La clave pública es ``ek_mlkem ‖ pk_x25519`` (1216 B), el encapsulado es
  ``ct_mlkem ‖ pk_efímera_x25519`` (1120 B) y el secreto es ``ss_mlkem ‖ ss_x25519``
  (64 B), que TLS introduce en su derivación de claves (HKDF).
- ML-DSA-44 + Ed25519: firma híbrida «compuesta», simplificada (se firman ambas y se
  exige que verifiquen ambas). Los borradores del IETF añaden separación de dominio.

``cryptography`` guarda las claves privadas PQC como semilla (64 B en ML-KEM y 32 B en
ML-DSA). El tamaño expandido que definen los FIPS se documenta aparte.
"""

from __future__ import annotations

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import ed25519, mldsa, mlkem, x25519

from pqcbench.schemes import HYBRID, KEM, POST_QUANTUM, Signature

# Tamaños de FIPS 203 (ML-KEM) y FIPS 204 (ML-DSA), en bytes.
FIPS203 = {
    768: {"pk": 1184, "ct": 1088, "ss": 32, "dk": 2400, "seed": 64},
    1024: {"pk": 1568, "ct": 1568, "ss": 32, "dk": 3168, "seed": 64},
}
FIPS204 = {
    44: {"pk": 1312, "sig": 2420, "sk": 2560, "seed": 32},
    65: {"pk": 1952, "sig": 3309, "sk": 4032, "seed": 32},
    87: {"pk": 2592, "sig": 4627, "sk": 4896, "seed": 32},
}

_MLKEM = {
    768: (mlkem.MLKEM768PrivateKey, mlkem.MLKEM768PublicKey, "NIST nivel 3"),
    1024: (mlkem.MLKEM1024PrivateKey, mlkem.MLKEM1024PublicKey, "NIST nivel 5"),
}
_MLDSA = {
    44: (mldsa.MLDSA44PrivateKey, mldsa.MLDSA44PublicKey, "NIST nivel 2"),
    65: (mldsa.MLDSA65PrivateKey, mldsa.MLDSA65PublicKey, "NIST nivel 3"),
    87: (mldsa.MLDSA87PrivateKey, mldsa.MLDSA87PublicKey, "NIST nivel 5"),
}


class MLKEM(KEM):
    family = POST_QUANTUM
    quantum_safe = True
    ephemeral = True

    def __init__(self, level: int):
        self.level = level
        self._priv, self._pub, self.security = _MLKEM[level]
        self.name = f"ML-KEM-{level}"
        self.expanded_sk = FIPS203[level]["dk"]

    def keygen(self):
        sk = self._priv.generate()
        return sk, sk.public_key().public_bytes_raw()

    def encaps(self, pk: bytes):
        return self._pub.from_public_bytes(pk).encapsulate()

    def decaps(self, sk, ct: bytes) -> bytes:
        return sk.decapsulate(ct)

    def sk_bytes(self, sk) -> int:
        return len(sk.private_bytes_raw())  # semilla (d ‖ z) de 64 bytes


class X25519MLKEM768(KEM):
    """Intercambio híbrido al estilo de TLS 1.3 (componente ML-KEM primero)."""

    name = "X25519MLKEM768"
    family = HYBRID
    security = "NIST nivel 3 + ≈128 bits clásicos"
    quantum_safe = True
    ephemeral = True
    _PK_MLKEM = FIPS203[768]["pk"]
    _CT_MLKEM = FIPS203[768]["ct"]

    def keygen(self):
        sk_m = mlkem.MLKEM768PrivateKey.generate()
        sk_x = x25519.X25519PrivateKey.generate()
        pk = sk_m.public_key().public_bytes_raw() + sk_x.public_key().public_bytes_raw()
        return (sk_m, sk_x), pk

    def encaps(self, pk: bytes):
        pk_m = mlkem.MLKEM768PublicKey.from_public_bytes(pk[: self._PK_MLKEM])
        pk_x = x25519.X25519PublicKey.from_public_bytes(pk[self._PK_MLKEM :])
        ss_m, ct_m = pk_m.encapsulate()
        eph = x25519.X25519PrivateKey.generate()
        ss_x = eph.exchange(pk_x)
        return ss_m + ss_x, ct_m + eph.public_key().public_bytes_raw()

    def decaps(self, sk, ct: bytes) -> bytes:
        sk_m, sk_x = sk
        ss_m = sk_m.decapsulate(ct[: self._CT_MLKEM])
        ss_x = sk_x.exchange(x25519.X25519PublicKey.from_public_bytes(ct[self._CT_MLKEM :]))
        return ss_m + ss_x

    def sk_bytes(self, sk) -> int:
        sk_m, sk_x = sk
        return len(sk_m.private_bytes_raw()) + len(sk_x.private_bytes_raw())


class MLDSA(Signature):
    family = POST_QUANTUM
    quantum_safe = True

    def __init__(self, level: int):
        self.level = level
        self._priv, self._pub, self.security = _MLDSA[level]
        self.name = f"ML-DSA-{level}"
        self.expanded_sk = FIPS204[level]["sk"]

    def keygen(self):
        sk = self._priv.generate()
        return sk, sk.public_key().public_bytes_raw()

    def sign(self, sk, msg: bytes) -> bytes:
        return sk.sign(msg)  # firma «hedged»: aleatorizada

    def verify(self, pk: bytes, msg: bytes, sig: bytes) -> bool:
        try:
            self._pub.from_public_bytes(pk).verify(sig, msg)
            return True
        except InvalidSignature:
            return False

    def sk_bytes(self, sk) -> int:
        return len(sk.private_bytes_raw())  # semilla ξ de 32 bytes


class MLDSA44Ed25519(Signature):
    """Firma híbrida compuesta (simplificada): ML-DSA-44 ‖ Ed25519. Válida solo si ambas lo son."""

    name = "ML-DSA-44+Ed25519"
    family = HYBRID
    security = "NIST nivel 2 + ≈128 bits clásicos"
    quantum_safe = True
    _PK_MLDSA = FIPS204[44]["pk"]
    _SIG_MLDSA = FIPS204[44]["sig"]

    def keygen(self):
        sk_m = mldsa.MLDSA44PrivateKey.generate()
        sk_e = ed25519.Ed25519PrivateKey.generate()
        pk = sk_m.public_key().public_bytes_raw() + sk_e.public_key().public_bytes_raw()
        return (sk_m, sk_e), pk

    def sign(self, sk, msg: bytes) -> bytes:
        sk_m, sk_e = sk
        return sk_m.sign(msg) + sk_e.sign(msg)

    def verify(self, pk: bytes, msg: bytes, sig: bytes) -> bool:
        try:
            mldsa.MLDSA44PublicKey.from_public_bytes(pk[: self._PK_MLDSA]).verify(
                sig[: self._SIG_MLDSA], msg
            )
            ed25519.Ed25519PublicKey.from_public_bytes(pk[self._PK_MLDSA :]).verify(
                sig[self._SIG_MLDSA :], msg
            )
            return True
        except (InvalidSignature, ValueError):
            return False

    def sk_bytes(self, sk) -> int:
        sk_m, sk_e = sk
        return len(sk_m.private_bytes_raw()) + len(sk_e.private_bytes_raw())


def kems() -> list[KEM]:
    return [MLKEM(768), MLKEM(1024), X25519MLKEM768()]


def signatures() -> list[Signature]:
    return [MLDSA(44), MLDSA(65), MLDSA(87), MLDSA44Ed25519()]
