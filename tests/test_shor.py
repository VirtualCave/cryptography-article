import random

import numpy as np
import pytest

from pqcbench.quantum import shor


def test_modmul_unitary_is_a_controlled_permutation():
    U = shor.modmul_unitary(7, 15, 4)
    assert np.allclose(U.conj().T @ U, np.eye(32))
    # control=1, y=1 (índice 1 + 2·1 = 3) → y = 7 (índice 1 + 2·7 = 15)
    assert U[15, 3] == 1
    # control=0: identidad
    assert U[2, 2] == 1
    # y ≥ N: identidad incluso con el control activo
    assert U[1 + 2 * 15, 1 + 2 * 15] == 1


def test_qpe_distribution_n15_a7():
    """Con N=15 y a=7 (orden 4) y t=8 solo pueden salir 0, 64, 128 y 192, con prob. 1/4."""
    res = shor.run_order_finding(7, 15, shots=4000, seed=3)
    counts = res["counts"]
    assert set(counts) <= {0, 64, 128, 192}
    for m in (0, 64, 128, 192):
        assert counts.get(m, 0) / 4000 == pytest.approx(0.25, abs=0.04)
    # 64 y 192 dan r=4 directamente; 128 da r=2 y su múltiplo 4 también funciona; 0 falla.
    assert res["success_prob"] == pytest.approx(0.75, abs=0.04)
    assert res["qubits"] == 12


def test_order_from_measurement():
    assert shor.order_from_measurement(64, 8, 7, 15) == 4
    assert shor.order_from_measurement(128, 8, 7, 15) == 4  # vía el múltiplo 2·2
    assert shor.order_from_measurement(0, 8, 7, 15) is None
    assert shor.factors_from_order(7, 4, 15) == (3, 5)
    assert shor.factors_from_order(14, 2, 15) is None  # 14 ≡ −1: caso sin éxito


@pytest.mark.parametrize("N,expected", [(15, (3, 5)), (21, (3, 7))])
def test_shor_factors_small_semiprimes(N, expected):
    assert shor.factor(N, shots=128, seed=1) == expected


def test_classical_helpers():
    rng = random.Random(0)
    assert shor.is_probable_prime(2_147_483_647)
    assert not shor.is_probable_prime(2_147_483_647 * 3)
    N, p, q = shor.semiprime(64, rng)
    assert N.bit_length() == 64 and p * q == N and shor.is_probable_prime(p) and shor.is_probable_prime(q)
    g = shor.pollard_brent(N, seed=1)
    assert g in (p, q)
    assert shor.trial_division(10403) == 101  # 101 · 103
