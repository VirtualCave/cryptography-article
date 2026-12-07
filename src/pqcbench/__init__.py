"""pqcbench: criptografía postcuántica frente a clásica, con demos cuánticas en Qiskit.

Módulos principales:

- ``harness``: medición de tiempos por lotes y estadísticos.
- ``classical`` / ``pqc``: esquemas KEM y de firma (clásicos, postcuánticos e híbridos).
- ``symmetric``: rendimiento de AES/ChaCha20 y funciones hash.
- ``tls_model``: bytes criptográficos de un handshake TLS 1.3.
- ``openssl_speed``: el mismo cálculo con ``openssl speed`` (código nativo, sin Python).
- ``quantum.shor`` / ``quantum.bb84``: la amenaza (Shor) y la criptografía cuántica (BB84).
- ``report``: CSV, figuras y tablas para el README.
"""

__version__ = "0.1.0"
