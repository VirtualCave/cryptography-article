"""Metadatos del entorno de ejecución, para que los resultados sean interpretables."""

from __future__ import annotations

import datetime as dt
import hashlib
import importlib.metadata as md
import os
import platform
import re
import subprocess
import sys
from pathlib import Path

PACKAGES = ("cryptography", "qiskit", "qiskit-aer", "numpy", "pandas", "matplotlib", "scipy")


def _run(cmd: list[str]) -> str:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        return out.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _sysctl(key: str) -> str:
    return _run(["sysctl", "-n", key]) if sys.platform == "darwin" else ""


def pyca_openssl_version() -> str:
    """Versión de OpenSSL enlazada en la rueda de ``cryptography``."""
    try:
        from cryptography.hazmat.backends.openssl.backend import backend

        return backend.openssl_version_text()
    except Exception:  # pragma: no cover - depende de la build
        return "desconocida"


def power_status() -> dict[str, str | bool | None]:
    """Fuente de alimentación y modo de bajo consumo (solo macOS)."""
    if sys.platform != "darwin":
        return {"source": None, "low_power_mode": None}
    batt = _run(["pmset", "-g", "batt"])
    m = re.search(r"drawing from '([^']+)'", batt)
    settings = _run(["pmset", "-g"])
    lpm = re.search(r"lowpowermode\s+(\d)", settings)
    return {
        "source": m.group(1) if m else None,
        "low_power_mode": (lpm.group(1) == "1") if lpm else None,
    }


# El informe solo da formato a los resultados: cambiarlo no altera lo medido.
NOT_MEASUREMENT = {"report.py"}


def source_hash(root: Path | None = None) -> str:
    """SHA-256 del código de medición de ``pqcbench`` (sustituye al commit, ya que no hay git).

    Excluye ``report.py``, que solo genera figuras y tablas a partir de ``results/``.
    """
    root = root or Path(__file__).resolve().parent
    h = hashlib.sha256()
    for path in sorted(root.rglob("*.py")):
        if path.name in NOT_MEASUREMENT and path.parent == root:
            continue
        h.update(str(path.relative_to(root)).encode())
        h.update(path.read_bytes())
    return h.hexdigest()


def collect(mode: str, seed: int, openssl_info: dict | None = None) -> dict:
    """Devuelve un diccionario serializable con el entorno de la ejecución."""
    versions = {}
    for pkg in PACKAGES:
        try:
            versions[pkg] = md.version(pkg)
        except md.PackageNotFoundError:
            versions[pkg] = None
    perf = _sysctl("hw.perflevel0.physicalcpu")
    eff = _sysctl("hw.perflevel1.physicalcpu")
    mem = _sysctl("hw.memsize")
    return {
        "timestamp": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "mode": mode,
        "seed": seed,
        "argv": sys.argv,
        "platform": platform.platform(),
        "machine": platform.machine(),
        "macos": platform.mac_ver()[0] or None,
        "cpu": _sysctl("machdep.cpu.brand_string") or platform.processor(),
        "hw_model": _sysctl("hw.model") or None,
        "performance_cores": int(perf) if perf.isdigit() else None,
        "efficiency_cores": int(eff) if eff.isdigit() else None,
        "memory_gb": round(int(mem) / 2**30, 1) if mem.isdigit() else None,
        "power": power_status(),
        "python": sys.version.split()[0],
        "packages": versions,
        "pyca_openssl": pyca_openssl_version(),
        "openssl_cli": openssl_info,
        "source_sha256": source_hash(),
        "pid": os.getpid(),
    }
