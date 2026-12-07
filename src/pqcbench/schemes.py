"""Interfaces comunes para mecanismos de encapsulado de claves (KEM) y firmas.

Todos los esquemas (clásicos, postcuánticos e híbridos) exponen la misma interfaz,
de modo que el benchmark los trata igual. Las claves públicas viajan como ``bytes``
y cada operación las deserializa, como ocurriría al recibirlas por la red.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

CLASSICAL = "Clásica"
POST_QUANTUM = "Postcuántica"
HYBRID = "Híbrida"


class KEM(ABC):
    """Mecanismo de encapsulado de claves: keygen → encaps(pk) → decaps(sk, ct)."""

    name: str
    family: str
    security: str  # nivel de seguridad aproximado, en texto
    quantum_safe: bool
    ephemeral: bool  # ¿se genera un par de claves nuevo en cada conexión?

    @abstractmethod
    def keygen(self) -> tuple[Any, bytes]:
        """Devuelve (clave privada, clave pública serializada)."""

    @abstractmethod
    def encaps(self, pk: bytes) -> tuple[bytes, bytes]:
        """Devuelve (secreto compartido, texto cifrado/encapsulado)."""

    @abstractmethod
    def decaps(self, sk: Any, ct: bytes) -> bytes:
        """Recupera el secreto compartido a partir del encapsulado."""

    @abstractmethod
    def sk_bytes(self, sk: Any) -> int:
        """Tamaño de la clave privada tal y como se almacena (semilla o PKCS#8)."""

    def sizes(self) -> dict[str, int]:
        sk, pk = self.keygen()
        ss, ct = self.encaps(pk)
        return {"pk": len(pk), "ct": len(ct), "ss": len(ss), "sk": self.sk_bytes(sk)}


class Signature(ABC):
    """Esquema de firma: keygen → sign(sk, m) → verify(pk, m, s)."""

    name: str
    family: str
    security: str
    quantum_safe: bool

    @abstractmethod
    def keygen(self) -> tuple[Any, bytes]:
        """Devuelve (clave privada, clave pública serializada)."""

    @abstractmethod
    def sign(self, sk: Any, msg: bytes) -> bytes: ...

    @abstractmethod
    def verify(self, pk: bytes, msg: bytes, sig: bytes) -> bool:
        """``True`` si la firma es válida. No lanza excepciones por firmas inválidas."""

    @abstractmethod
    def sk_bytes(self, sk: Any) -> int: ...

    def sizes(self, msg: bytes = b"\x00" * 256) -> dict[str, int]:
        sk, pk = self.keygen()
        sig = self.sign(sk, msg)
        return {"pk": len(pk), "sig": len(sig), "sk": self.sk_bytes(sk)}


def all_kems() -> list[KEM]:
    from pqcbench import classical, pqc

    return [*classical.kems(), *pqc.kems()]


def all_signatures() -> list[Signature]:
    from pqcbench import classical, pqc

    return [*classical.signatures(), *pqc.signatures()]
