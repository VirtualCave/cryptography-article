import numpy as np
import pytest

from pqcbench.quantum import bb84


def test_h2():
    assert bb84.h2(0.0) == 0.0
    assert bb84.h2(0.5) == pytest.approx(1.0)
    assert bb84.h2(0.11) == pytest.approx(0.4999, abs=1e-3)


def test_asymptotic_threshold_is_about_11_percent():
    assert bb84.asymptotic_key_fraction(0.10) > 0
    assert bb84.asymptotic_key_fraction(0.12) == 0


def test_no_eve_no_noise_gives_identical_keys():
    res = bb84.run_protocol(4000, seed=11)
    assert res.qber_sample == 0.0 and res.qber_key_true == 0.0
    assert not res.aborted and res.keys_match and res.final_bits > 0
    assert 0.45 < res.n_sifted / res.n_qubits < 0.55


def test_full_intercept_resend_is_detected():
    res = bb84.run_protocol(4000, eve_fraction=1.0, seed=12)
    assert res.qber_sample == pytest.approx(0.25, abs=0.04)
    assert res.aborted and res.final_bits == 0


def test_depolarizing_noise_sets_qber_to_half_lambda():
    tx = bb84.transmit(8000, depol=0.10, seed=13)
    sifted = tx.alice_bases == tx.bob_bases
    qber = (tx.alice_bits[sifted] != tx.bob_bits[sifted]).mean()
    assert qber == pytest.approx(0.05, abs=0.015)


def test_cascade_corrects_errors():
    rng = np.random.default_rng(5)
    alice = rng.integers(0, 2, 20000, dtype=np.uint8)
    bob = alice.copy()
    flips = rng.random(alice.size) < 0.02
    bob[flips] ^= 1
    corrected, leaked = bb84.cascade(alice, bob, 0.02, rng)
    assert np.array_equal(alice, corrected)
    # La fuga debe rondar n·h(0,02) ≈ 2829 bits: Cascade suele quedarse en 1,1-1,2×.
    assert 2829 < leaked < 1.4 * 2829


def test_toeplitz_hash_is_linear():
    rng = np.random.default_rng(6)
    x = rng.integers(0, 2, 500, dtype=np.uint8)
    y = rng.integers(0, 2, 500, dtype=np.uint8)
    seed = rng.integers(0, 2, 500 + 200 - 1, dtype=np.uint8)
    hx, hy, hxy = (bb84.toeplitz_hash(v, 200, seed) for v in (x, y, x ^ y))
    assert np.array_equal(hx ^ hy, hxy)
    assert len(hx) == 200
