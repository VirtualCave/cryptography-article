from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from pqcbench import symmetric


def test_all_cases_run():
    for case in symmetric.CASES:
        op = symmetric.make_op(case, 4096, seed=1)
        op()


def test_encrypt_into_produces_valid_ciphertext():
    key = AESGCM.generate_key(bit_length=256)
    aead = AESGCM(key)
    nonce, data = bytes(12), b"x" * 1000
    buf = bytearray(len(data) + 16)
    aead.encrypt_into(nonce, data, None, buf)
    assert aead.decrypt(nonce, bytes(buf), None) == data
