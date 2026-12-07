"""Benchmark nativo con ``openssl speed``.

Ejecuta el mismo código C que usa ``cryptography`` (OpenSSL), pero sin Python de por
medio. Así se separa el coste del algoritmo del coste del *binding*.

Con ``-mr`` OpenSSL escribe en *stderr* pares de líneas:

    +DTP:<descripción>:<segundos>         qué se va a medir
    +R<n>:<operaciones>:...:<segundos>    cuántas operaciones cupieron

Los resúmenes ``+F`` de *stdout* cambian de formato entre OpenSSL 3.5 y 4.x, así que
se ignoran y se usan los pares +DTP/+R. Con ``-elapsed`` se mide tiempo de reloj
(por defecto OpenSSL divide por tiempo de CPU).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess

CANDIDATES = (
    "/opt/homebrew/opt/openssl@4/bin/openssl",
    "/opt/homebrew/opt/openssl@3/bin/openssl",
    "/usr/local/opt/openssl@3/bin/openssl",
)

QUICK_ALGORITHMS = ("ML-KEM-768", "X25519", "ML-DSA-44", "ed25519")
FULL_ALGORITHMS = (
    "ML-KEM-512",
    "ML-KEM-768",
    "ML-KEM-1024",
    "X25519MLKEM768",
    "X25519",
    "ecdhx25519",
    "ecdhp256",
    "ML-DSA-44",
    "ML-DSA-65",
    "ML-DSA-87",
    "SLH-DSA-SHA2-128f",
    "SLH-DSA-SHA2-128s",
    "ecdsap256",
    "ed25519",
    "rsa2048",
    "rsa3072",
)

_VERSION_RE = re.compile(r"^OpenSSL (\d+)\.(\d+)\.(\d+)")


def version(binary: str) -> str | None:
    try:
        out = subprocess.run([binary, "version"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout.strip().splitlines()[0] if out.stdout.strip() else None


def supports_pqc(version_line: str | None) -> bool:
    """OpenSSL ≥ 3.5 incluye ML-KEM, ML-DSA y SLH-DSA. LibreSSL (macOS) no."""
    if not version_line:
        return False
    m = _VERSION_RE.match(version_line)
    return bool(m) and (int(m.group(1)), int(m.group(2))) >= (3, 5)


def find_openssl() -> tuple[str, str] | None:
    """Devuelve (ruta, versión) del primer OpenSSL con soporte PQC.

    Orden: variable ``PQCBENCH_OPENSSL``, el ``openssl`` del PATH y rutas de Homebrew.
    """
    seen: set[str] = set()
    for candidate in (os.environ.get("PQCBENCH_OPENSSL"), shutil.which("openssl"), *CANDIDATES):
        if not candidate or candidate in seen or not os.path.exists(candidate):
            continue
        seen.add(candidate)
        v = version(candidate)
        if supports_pqc(v):
            return candidate, v
    return None


def _normalize(alg: str, kind: str) -> str:
    m = re.fullmatch(r"rsa(\d+)", alg)
    if m:
        return f"RSA-{m.group(1)} (KEM RSASVE)" if kind == "kem" else f"RSA-{m.group(1)} (firma)"
    if alg == "X25519" and kind == "kem":
        return "X25519 (DHKEM)"
    return alg


def _label(fields: list[str], code: int) -> tuple[str, str, str] | None:
    """Traduce la descripción de una línea +DTP a (algoritmo, operación, tipo)."""
    # Bloques genéricos de OpenSSL ≥ 3.5: KEM (R15-R17) y firmas (R18-R20).
    if len(fields) == 2 and code in (15, 16, 17):
        alg, op = fields
        return _normalize(alg, "kem"), op, "kem"
    if len(fields) == 2 and code in (18, 19, 20):
        alg, op = fields
        return _normalize(alg, "firma"), ("sign" if op == "signs" else op), "firma"
    if len(fields) != 3:
        return None
    bits, a, b = fields
    if b.startswith("rsa "):  # «rsa sign», «rsa verify», «rsa encrypt», «rsa decrypt»
        return f"RSA-{bits} (clásico)", b.split()[1], "rsa"
    if a in ("sign", "verify"):
        if b in ("Ed25519", "Ed448"):
            return b, a, "firma"
        if bits == "256" and b in ("prime256v1", "ecdsa"):
            return "ECDSA P-256", a, "firma"
        return f"ECDSA {b} ({bits} bits)", a, "firma"
    if a == "":
        if bits == "253" or b == "X25519":
            return "X25519 (ECDH)", "derive", "ecdh"
        if bits == "256":
            return "ECDH P-256", "derive", "ecdh"
        return f"ECDH {b} ({bits} bits)", "derive", "ecdh"
    return None


def parse_mr(stderr: str) -> list[dict]:
    """Extrae filas {algorithm, op, kind, ops_per_s, us_per_op, count, seconds}."""
    rows: list[dict] = []
    pending: list[str] | None = None
    for raw in stderr.splitlines():
        line = raw.strip()
        if line.startswith("+DTP:"):
            pending = line[len("+DTP:") :].split(":")
        elif line.startswith("+R") and pending is not None:
            parts = line.split(":")
            try:
                code = int(parts[0][2:])
                count = float(parts[1])
                elapsed = float(parts[-1])
            except (ValueError, IndexError):
                pending = None
                continue
            label = _label(pending[:-1], code)
            if label and count > 0 and elapsed > 0:
                alg, op, kind = label
                rows.append(
                    {
                        "algorithm": alg,
                        "op": op,
                        "kind": kind,
                        "ops_per_s": count / elapsed,
                        "us_per_op": 1e6 * elapsed / count,
                        "count": int(count),
                        "seconds": elapsed,
                    }
                )
            pending = None
    return rows


def run(algorithms: tuple[str, ...] | list[str], seconds: int = 1, binary: str | None = None) -> dict:
    """Ejecuta ``openssl speed`` algoritmo a algoritmo (si uno falla, el resto sigue)."""
    found = (binary, version(binary)) if binary else find_openssl()
    if not found or not supports_pqc(found[1]):
        raise RuntimeError(
            "No se encontró OpenSSL ≥ 3.5 con soporte PQC. Instálalo (p. ej. `brew install openssl@3`) "
            "o indica la ruta con la variable PQCBENCH_OPENSSL."
        )
    path, ver = found
    rows: list[dict] = []
    errors: dict[str, str] = {}
    for alg in algorithms:
        cmd = [path, "speed", "-elapsed", "-mr", "-seconds", str(int(seconds)), alg]
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        parsed = parse_mr(proc.stderr)
        if not parsed:
            errors[alg] = (proc.stderr.strip().splitlines() or ["sin salida"])[-1]
        for row in parsed:
            row["requested"] = alg
        rows.extend(parsed)
    return {"binary": path, "version": ver, "rows": rows, "errors": errors}


def reference_x25519(binary: str | None = None) -> float | None:
    """Operaciones/s de X25519 (ECDH) nativo durante 1 s: sonda de deriva y prioridad."""
    try:
        result = run(["ecdhx25519"], seconds=1, binary=binary)
    except RuntimeError:
        return None
    for row in result["rows"]:
        if row["algorithm"] == "X25519 (ECDH)":
            return row["ops_per_s"]
    return None
