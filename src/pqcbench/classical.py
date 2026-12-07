"""Criptografía asimétrica clásica (vulnerable al algoritmo de Shor).

- KEM: RSA-OAEP (se cifra un secreto aleatorio de 32 bytes) y ECDH efímero-estático
  con X25519 y P-256 (el «encapsulado» es la clave pública efímera, como en DHKEM).
- Firmas: RSA-PSS, ECDSA P-256 y Ed25519.

Todas las operaciones usan ``cryptography`` (OpenSSL), igual que la parte postcuántica.
"""

from __future__ import annotations

import os

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, padding, rsa, x25519

from pqcbench.schemes import CLASSICAL, KEM, Signature

_DER = serialization.Encoding.DER
_SPKI = serialization.PublicFormat.SubjectPublicKeyInfo
_PKCS8 = serialization.PrivateFormat.PKCS8
_NOENC = serialization.NoEncryption()
_X962 = serialization.Encoding.X962
_UNCOMPRESSED = serialization.PublicFormat.UncompressedPoint

_OAEP = padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=None)
_PSS = padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.DIGEST_LENGTH)


class RSAOAEPKEM(KEM):
    """RSA como KEM: el emisor cifra 32 bytes aleatorios con RSA-OAEP (SHA-256).

    TLS 1.3 ya no usa transporte de claves RSA; se incluye como referencia clásica.
    La clave RSA es estática (se genera una vez), no por conexión.
    """

    family = CLASSICAL
    quantum_safe = False
    ephemeral = False

    def __init__(self, bits: int):
        self.bits = bits
        self.name = f"RSA-{bits}"
        self.security = "≈112 bits" if bits == 2048 else "≈128 bits"

    def keygen(self):
        sk = rsa.generate_private_key(public_exponent=65537, key_size=self.bits)
        return sk, sk.public_key().public_bytes(_DER, _SPKI)

    def encaps(self, pk: bytes):
        public = serialization.load_der_public_key(pk)
        secret = os.urandom(32)
        return secret, public.encrypt(secret, _OAEP)

    def decaps(self, sk, ct: bytes) -> bytes:
        return sk.decrypt(ct, _OAEP)

    def sk_bytes(self, sk) -> int:
        return len(sk.private_bytes(_DER, _PKCS8, _NOENC))


class X25519KEM(KEM):
    """ECDH con X25519: encapsular = clave efímera + intercambio con la clave del receptor."""

    name = "X25519"
    family = CLASSICAL
    security = "≈128 bits"
    quantum_safe = False
    ephemeral = True

    def keygen(self):
        sk = x25519.X25519PrivateKey.generate()
        return sk, sk.public_key().public_bytes_raw()

    def encaps(self, pk: bytes):
        peer = x25519.X25519PublicKey.from_public_bytes(pk)
        eph = x25519.X25519PrivateKey.generate()
        return eph.exchange(peer), eph.public_key().public_bytes_raw()

    def decaps(self, sk, ct: bytes) -> bytes:
        return sk.exchange(x25519.X25519PublicKey.from_public_bytes(ct))

    def sk_bytes(self, sk) -> int:
        return len(sk.private_bytes_raw())


class ECDHP256KEM(KEM):
    """ECDH con P-256 (secp256r1); el punto recibido se valida al deserializarlo."""

    name = "ECDH P-256"
    family = CLASSICAL
    security = "≈128 bits"
    quantum_safe = False
    ephemeral = True
    _curve = ec.SECP256R1()

    def keygen(self):
        sk = ec.generate_private_key(self._curve)
        return sk, sk.public_key().public_bytes(_X962, _UNCOMPRESSED)

    def encaps(self, pk: bytes):
        peer = ec.EllipticCurvePublicKey.from_encoded_point(self._curve, pk)
        eph = ec.generate_private_key(self._curve)
        return eph.exchange(ec.ECDH(), peer), eph.public_key().public_bytes(_X962, _UNCOMPRESSED)

    def decaps(self, sk, ct: bytes) -> bytes:
        peer = ec.EllipticCurvePublicKey.from_encoded_point(self._curve, ct)
        return sk.exchange(ec.ECDH(), peer)

    def sk_bytes(self, sk) -> int:
        return 32  # escalar privado de 256 bits


class RSAPSS(Signature):
    family = CLASSICAL
    quantum_safe = False

    def __init__(self, bits: int):
        self.bits = bits
        self.name = f"RSA-PSS-{bits}"
        self.security = "≈112 bits" if bits == 2048 else "≈128 bits"

    def keygen(self):
        sk = rsa.generate_private_key(public_exponent=65537, key_size=self.bits)
        return sk, sk.public_key().public_bytes(_DER, _SPKI)

    def sign(self, sk, msg: bytes) -> bytes:
        return sk.sign(msg, _PSS, hashes.SHA256())

    def verify(self, pk: bytes, msg: bytes, sig: bytes) -> bool:
        try:
            serialization.load_der_public_key(pk).verify(sig, msg, _PSS, hashes.SHA256())
            return True
        except InvalidSignature:
            return False

    def sk_bytes(self, sk) -> int:
        return len(sk.private_bytes(_DER, _PKCS8, _NOENC))


class ECDSAP256(Signature):
    name = "ECDSA P-256"
    family = CLASSICAL
    security = "≈128 bits"
    quantum_safe = False
    _curve = ec.SECP256R1()

    def keygen(self):
        sk = ec.generate_private_key(self._curve)
        return sk, sk.public_key().public_bytes(_X962, _UNCOMPRESSED)

    def sign(self, sk, msg: bytes) -> bytes:
        return sk.sign(msg, ec.ECDSA(hashes.SHA256()))

    def verify(self, pk: bytes, msg: bytes, sig: bytes) -> bool:
        try:
            public = ec.EllipticCurvePublicKey.from_encoded_point(self._curve, pk)
            public.verify(sig, msg, ec.ECDSA(hashes.SHA256()))
            return True
        except InvalidSignature:
            return False

    def sk_bytes(self, sk) -> int:
        return 32


class Ed25519(Signature):
    name = "Ed25519"
    family = CLASSICAL
    security = "≈128 bits"
    quantum_safe = False

    def keygen(self):
        sk = ed25519.Ed25519PrivateKey.generate()
        return sk, sk.public_key().public_bytes_raw()

    def sign(self, sk, msg: bytes) -> bytes:
        return sk.sign(msg)

    def verify(self, pk: bytes, msg: bytes, sig: bytes) -> bool:
        try:
            ed25519.Ed25519PublicKey.from_public_bytes(pk).verify(sig, msg)
            return True
        except InvalidSignature:
            return False

    def sk_bytes(self, sk) -> int:
        return len(sk.private_bytes_raw())


def kems() -> list[KEM]:
    return [RSAOAEPKEM(2048), RSAOAEPKEM(3072), ECDHP256KEM(), X25519KEM()]


def signatures() -> list[Signature]:
    return [RSAPSS(2048), RSAPSS(3072), ECDSAP256(), Ed25519()]
