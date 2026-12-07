import pytest

from pqcbench import pqc
from pqcbench.tls_model import (
    CONFIGS,
    INITCWND_BYTES,
    KEY_SHARES,
    SIG_ALGS,
    TLSConfig,
    quic_amplification_limit,
)

EXPECTED_SERVER_BYTES = {
    "X25519 + ECDSA P-256": 574,
    "X25519 + RSA-2048": 1532,
    "X25519MLKEM768 + ECDSA P-256": 1662,
    "ML-KEM-768 + ML-DSA-44": 15856,
    "ML-KEM-768 + ML-DSA-44 (SCT en ECDSA)": 11160,
    "ML-KEM-768 + ML-DSA-65": 21581,
    "ML-KEM-1024 + ML-DSA-87": 29931,
}


@pytest.mark.parametrize("config", CONFIGS, ids=lambda c: c.name)
def test_server_bytes(config: TLSConfig):
    assert config.server_bytes() == EXPECTED_SERVER_BYTES[config.name]


def test_initcwnd_classification():
    fits = {c.name: c.fits_initcwnd() for c in CONFIGS}
    assert fits["X25519MLKEM768 + ECDSA P-256"]
    assert not fits["ML-KEM-768 + ML-DSA-44"]
    assert INITCWND_BYTES == 14480


def test_key_share_sizes_match_fips203():
    for level in (768, 1024):
        f = pqc.FIPS203[level]
        assert KEY_SHARES[f"ML-KEM-{level}"] == (f["pk"], f["ct"])
    assert KEY_SHARES["X25519MLKEM768"] == (1184 + 32, 1088 + 32)


def test_spki_sizes_match_real_keys():
    """Los tamaños SPKI del modelo coinciden con claves reales serializadas por pyca."""
    from cryptography.hazmat.primitives import serialization as s
    from cryptography.hazmat.primitives.asymmetric import ec, ed25519, mldsa, rsa

    def spki(key):
        return len(key.public_key().public_bytes(s.Encoding.DER, s.PublicFormat.SubjectPublicKeyInfo))

    assert SIG_ALGS["ECDSA P-256"][0] == spki(ec.generate_private_key(ec.SECP256R1()))
    assert SIG_ALGS["RSA-2048"][0] == spki(rsa.generate_private_key(public_exponent=65537, key_size=2048))
    assert SIG_ALGS["Ed25519"][0] == spki(ed25519.Ed25519PrivateKey.generate())
    assert SIG_ALGS["ML-DSA-44"][0] == spki(mldsa.MLDSA44PrivateKey.generate())
    assert SIG_ALGS["ML-DSA-65"][0] == spki(mldsa.MLDSA65PrivateKey.generate())
    assert SIG_ALGS["ML-DSA-87"][0] == spki(mldsa.MLDSA87PrivateKey.generate())


def test_quic_amplification_limit():
    assert quic_amplification_limit(500) == 3600
    assert quic_amplification_limit(1700) == 7200
