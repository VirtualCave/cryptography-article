"""Línea de órdenes: ``python -m pqcbench <suite> [--quick | --full] [--update-readme]``.

Ejemplos::

    uv run python -m pqcbench all --quick            # todo, versión rápida (unos 2 minutos)
    uv run python -m pqcbench all --full --update-readme
    uv run python -m pqcbench bb84 --full            # una sola suite
    uv run python -m pqcbench report --update-readme  # rehacer figuras y tablas sin medir
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from pqcbench import env, openssl_speed, report, suites

TITLES = {
    "asym": "KEM y firmas: clásica, postcuántica e híbrida",
    "sym": "Criptografía simétrica",
    "tls": "Modelo de bytes de TLS 1.3",
    "openssl": "OpenSSL nativo (openssl speed)",
    "shor": "Algoritmo de Shor en Qiskit y factorización clásica",
    "bb84": "BB84 en Qiskit",
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m pqcbench",
        description="Benchmarks de criptografía postcuántica frente a la clásica, y demos cuánticas (Shor y BB84) con Qiskit.",
    )
    parser.add_argument(
        "suite",
        choices=["all", *suites.SUITES, "report"],
        help="all (todo), asym (KEM y firmas), sym (simétrica), tls (bytes del handshake), openssl "
        "(openssl speed nativo), shor, bb84 o report (solo rehace figuras y tablas)",
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--quick", action="store_true", help="perfil rápido (por defecto)")
    mode.add_argument("--full", action="store_true", help="perfil completo: 3 pasadas y más tamaños")
    parser.add_argument("--seed", type=int, default=2026, help="semilla (por defecto, 2026)")
    parser.add_argument("--out", type=Path, default=Path("results"), help="carpeta de resultados (por defecto, results)")
    parser.add_argument("--update-readme", action="store_true", help="inyecta las tablas entre los marcadores RESULTS del README")
    parser.add_argument("--readme", type=Path, default=Path("README.md"), help="README que se actualiza")
    parser.add_argument("--no-caffeinate", action="store_true", help="no impedir el reposo del Mac durante la medición")
    args = parser.parse_args(argv)

    profile = suites.FULL if args.full else suites.QUICK
    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)

    if args.suite != "report":
        names = list(suites.SUITES) if args.suite == "all" else [args.suite]
        caffeinate = None
        if sys.platform == "darwin" and not args.no_caffeinate and shutil.which("caffeinate"):
            # -i impide el reposo por inactividad; -w lo ata a este proceso.
            caffeinate = subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
        timed = any(n in suites.TIMED_SUITES for n in names)
        found = openssl_speed.find_openssl()
        environment = env.collect(profile.name, args.seed, {"binary": found[0], "version": found[1]} if found else None)
        drift_start = None
        if timed:
            print("Sonda de deriva inicial (X25519, 1 s)…", flush=True)
            drift_start = suites.drift_probe()
        t0 = time.perf_counter()
        try:
            for name in names:
                print(f"\n== {TITLES[name]} · perfil {profile.name} ==", flush=True)
                t = time.perf_counter()
                suites.SUITES[name](profile, args.seed, out)
                print(f"   ({time.perf_counter() - t:.0f} s)", flush=True)
        finally:
            if caffeinate is not None:
                caffeinate.terminate()
        if drift_start is not None:
            drift_end = suites.drift_probe()
            change = drift_end["ops_per_s"] / drift_start["ops_per_s"] - 1
            environment["drift"] = {
                "source": drift_start["source"],
                "start_ops_per_s": round(drift_start["ops_per_s"], 1),
                "end_ops_per_s": round(drift_end["ops_per_s"], 1),
                "change": round(change, 4),
            }
            print(f"\nDeriva de X25519: {change:+.1%} entre el principio y el final", flush=True)
            if abs(change) > 0.10:
                print(
                    "AVISO: el rendimiento ha cambiado más de un 10 % durante la medición "
                    "(¿estrangulamiento térmico, batería o procesos en segundo plano?). Repite la ejecución.",
                    flush=True,
                )
            environment["suites"] = names
            environment["duration_s"] = round(time.perf_counter() - t0, 1)
            (out / "environment.json").write_text(json.dumps(environment, indent=2, ensure_ascii=False) + "\n")
        elif not (out / "environment.json").exists():
            environment["suites"] = names
            (out / "environment.json").write_text(json.dumps(environment, indent=2, ensure_ascii=False) + "\n")

    report.build(out, readme=args.readme if args.update_readme else None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
