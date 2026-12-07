from pathlib import Path

import pytest

from pqcbench.openssl_speed import parse_mr, supports_pqc

FIXTURES = Path(__file__).parent / "fixtures"


def _index(rows):
    return {(r["algorithm"], r["op"]): r for r in rows}


def test_parse_openssl_4_1():
    rows = _index(parse_mr((FIXTURES / "openssl_speed_4.1.1.stderr.txt").read_text()))
    assert rows[("ML-KEM-768", "encaps")]["ops_per_s"] == pytest.approx(69405 / 1.01)
    assert rows[("X25519MLKEM768", "decaps")]["count"] == 24629
    assert rows[("ML-DSA-44", "sign")]["ops_per_s"] == pytest.approx(5305)
    assert rows[("SLH-DSA-SHA2-128f", "sign")]["ops_per_s"] == pytest.approx(360)
    assert rows[("Ed25519", "sign")]["ops_per_s"] == pytest.approx(66028 / 1.01)
    assert rows[("ECDSA P-256", "verify")]["ops_per_s"] == pytest.approx(32490)
    assert rows[("X25519 (ECDH)", "derive")]["ops_per_s"] == pytest.approx(58867)
    assert rows[("RSA-2048 (clásico)", "decrypt")]["ops_per_s"] == pytest.approx(3258 / 1.01)
    assert rows[("RSA-2048 (KEM RSASVE)", "keygen")]["count"] == 47
    assert rows[("RSA-2048 (firma)", "keygen")]["count"] == 41
    assert rows[("ML-DSA-44", "sign")]["kind"] == "firma"
    assert rows[("ML-KEM-768", "keygen")]["kind"] == "kem"


def test_parse_openssl_3_5_legacy_formats():
    rows = _index(parse_mr((FIXTURES / "openssl_speed_3.5.10.stderr.txt").read_text()))
    # En 3.5, Ed25519 usa una línea +R de 5 campos y ECDH/ECDSA otro texto.
    assert rows[("Ed25519", "sign")]["ops_per_s"] == pytest.approx(66625)
    assert rows[("Ed25519", "verify")]["ops_per_s"] == pytest.approx(26592 / 1.01)
    assert rows[("X25519 (ECDH)", "derive")]["ops_per_s"] == pytest.approx(57482)
    assert rows[("ECDSA P-256", "sign")]["ops_per_s"] == pytest.approx(97432)
    assert rows[("ML-KEM-768", "decaps")]["count"] == 44256


def test_parse_inline_dhkem_and_p256():
    sample = "\n".join(
        [
            "+DTP:256::prime256v1:1",
            "+R9:44000:prime256v1:1.00",
            "+DTP:X25519:keygen:1",
            "+R15:50000:X25519:1.00",
            "garbage line",
        ]
    )
    rows = _index(parse_mr(sample))
    assert rows[("ECDH P-256", "derive")]["ops_per_s"] == pytest.approx(44000)
    assert rows[("X25519 (DHKEM)", "keygen")]["ops_per_s"] == pytest.approx(50000)


@pytest.mark.parametrize(
    "line,expected",
    [
        ("OpenSSL 4.1.1 1 Dec 2026 (Library: OpenSSL 4.1.1 1 Dec 2026)", True),
        ("OpenSSL 3.5.10 27 Oct 2026", True),
        ("OpenSSL 3.0.13 30 Jan 2024", False),
        ("LibreSSL 3.3.6", False),
        (None, False),
    ],
)
def test_supports_pqc(line, expected):
    assert supports_pqc(line) is expected
