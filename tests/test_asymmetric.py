import pytest

from pqcbench import classical, pqc
from pqcbench.schemes import all_kems, all_signatures

KEMS = all_kems()
SIGNATURES = all_signatures()


@pytest.mark.parametrize("kem", KEMS, ids=lambda k: k.name)
def test_kem_roundtrip(kem):
    sk, pk = kem.keygen()
    ss, ct = kem.encaps(pk)
    assert kem.decaps(sk, ct) == ss


@pytest.mark.parametrize("kem", KEMS, ids=lambda k: k.name)
def test_kem_tampered_ciphertext_never_yields_the_secret(kem):
    sk, pk = kem.keygen()
    ss, ct = kem.encaps(pk)
    bad = bytearray(ct)
    bad[len(bad) // 2] ^= 0x01
    try:
        recovered = kem.decaps(sk, bytes(bad))
    except ValueError:
        return  # RSA-OAEP o un punto P-256 inválido: error explícito
    # ML-KEM usa «rechazo implícito»: devuelve otro secreto en lugar de un error.
    assert recovered != ss


def test_mlkem_sizes_match_fips203():
    for level in (768, 1024):
        sizes = pqc.MLKEM(level).sizes()
        f = pqc.FIPS203[level]
        assert sizes == {"pk": f["pk"], "ct": f["ct"], "ss": f["ss"], "sk": f["seed"]}


def test_hybrid_kem_sizes_match_tls_codepoint():
    assert pqc.X25519MLKEM768().sizes() == {"pk": 1216, "ct": 1120, "ss": 64, "sk": 96}


def test_classical_kem_sizes():
    assert classical.X25519KEM().sizes() == {"pk": 32, "ct": 32, "ss": 32, "sk": 32}
    assert classical.ECDHP256KEM().sizes() == {"pk": 65, "ct": 65, "ss": 32, "sk": 32}
    rsa2048 = classical.RSAOAEPKEM(2048).sizes()
    assert (rsa2048["pk"], rsa2048["ct"], rsa2048["ss"]) == (294, 256, 32)
    assert classical.RSAOAEPKEM(3072).sizes()["ct"] == 384


@pytest.mark.parametrize("sig", SIGNATURES, ids=lambda s: s.name)
def test_signature_roundtrip_and_tampering(sig):
    sk, pk = sig.keygen()
    msg = b"mensaje de prueba"
    signature = sig.sign(sk, msg)
    assert sig.verify(pk, msg, signature)
    assert not sig.verify(pk, msg + b"!", signature)
    bad = bytearray(signature)
    bad[len(bad) // 2] ^= 0x01
    assert not sig.verify(pk, msg, bytes(bad))


def test_mldsa_sizes_match_fips204():
    for level in (44, 65, 87):
        sizes = pqc.MLDSA(level).sizes()
        f = pqc.FIPS204[level]
        assert sizes == {"pk": f["pk"], "sig": f["sig"], "sk": f["seed"]}


def test_mldsa_signatures_are_randomized():
    scheme = pqc.MLDSA(44)
    sk, pk = scheme.keygen()
    a, b = scheme.sign(sk, b"m"), scheme.sign(sk, b"m")
    assert a != b  # firma «hedged»: nunca comparar firmas byte a byte
    assert scheme.verify(pk, b"m", a) and scheme.verify(pk, b"m", b)


def test_classical_signature_sizes():
    assert classical.Ed25519().sizes() == {"pk": 32, "sig": 64, "sk": 32}
    ecdsa = classical.ECDSAP256().sizes()
    assert ecdsa["pk"] == 65 and 68 <= ecdsa["sig"] <= 72
    assert classical.RSAPSS(2048).sizes()["sig"] == 256


def test_hybrid_signature_sizes():
    sizes = pqc.MLDSA44Ed25519().sizes()
    assert sizes == {"pk": 1312 + 32, "sig": 2420 + 64, "sk": 32 + 32}
