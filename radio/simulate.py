"""Paired Monte Carlo comparison of coherent QPSK receivers."""

import argparse
import json
import math
from pathlib import Path

import numpy as np

DB = tuple(range(0, 21, 2))
RHO = (0, 0.6, 0.9, 0.98)
POINTS = 80
SYMBOLS = 100_000
SEED = 2028
# Counterclockwise from the upper-right quadrant. Adjacent symbols differ by one bit.
CONSTELLATION = np.array([1+1j, -1+1j, -1-1j, 1-1j]) / math.sqrt(2)


def complex_normal(rng, shape):
    """Circular Gaussian draws with E[|z|^2] = 1."""
    return (rng.standard_normal(shape) + 1j * rng.standard_normal(shape)) / math.sqrt(2)


def correlated_channel(base, rho):
    """Correlate columns, preserving unit variance on every channel coefficient."""
    if not 0 <= rho < 1:
        raise ValueError("rho must be in [0, 1)")
    h = base.copy()
    h[..., 1] = rho * base[..., 0] + math.sqrt(1 - rho**2) * base[..., 1]
    return h


def error_counts(sent, estimate):
    """Gray QPSK maps one bit to each sign. Count both component errors."""
    return int(
        np.count_nonzero((sent.real < 0) != (estimate.real < 0))
        + np.count_nonzero((sent.imag < 0) != (estimate.imag < 0))
    )


def detect(h, y, noise_power):
    """Solve the square ZF system and the regularized MMSE normal equations.

    Shapes are (draws, 2, 2) for h and (draws, 2, 1) for the other arrays.
    Keeping the final dimension avoids NumPy version-dependent RHS conventions.
    """
    hermitian = h.conj().swapaxes(-2, -1)
    zf = np.linalg.solve(h, y)
    gram = hermitian @ h
    mmse = np.linalg.solve(gram + noise_power * np.eye(2), hermitian @ y)
    return zf, mmse


def summarize(q, estimate):
    sent = CONSTELLATION[q]
    errors = error_counts(sent, estimate)
    # First stream only for display. Use both streams for the BER above.
    points = [
        [round(float(z.real), 4), round(float(z.imag), 4), int(label)]
        for z, label in zip(estimate[:POINTS, 0, 0], q[:POINTS, 0, 0])
    ]
    return {"errors": errors, "ber": errors / (2 * sent.size), "points": points}


def run(symbols=SYMBOLS, seed=SEED):
    """Return plot-ready, JSON-compatible data. No file or network I/O."""
    if symbols < POINTS:
        raise ValueError(f"symbols must be at least {POINTS}")
    if seed < 0:
        raise ValueError("seed must be nonnegative")

    rng = np.random.default_rng(seed)
    # Each draw has two simultaneous streams, each with unit symbol energy.
    q = rng.integers(4, size=(symbols, 2, 1))
    x = CONSTELLATION[q]
    noise = complex_normal(rng, x.shape)
    base = complex_normal(rng, (symbols, 2, 2))
    ebn0 = 10 ** (np.array(DB) / 10)
    powers = 1 / (2 * ebn0)

    awgn = []
    for db, gamma, power in zip(DB, ebn0, powers):
        sent = x[:, 0, 0]
        received = sent + math.sqrt(power) * noise[:, 0, 0]
        errors = error_counts(sent, received)
        awgn.append({
            "db": db, "bits": 2 * symbols, "errors": errors,
            "ber": errors / (2 * symbols), "theory": 0.5 * math.erfc(math.sqrt(gamma)),
        })

    mimo = []
    for rho in RHO:
        h = correlated_channel(base, rho)
        clean = h @ x
        for db, power in zip(DB, powers):
            # Common random numbers across SNRs and receivers reduce comparison noise.
            received = clean + math.sqrt(power) * noise
            zf, mmse = detect(h, received, power)
            mimo.append({
                "rho": rho, "db": db, "bits": 4 * symbols,
                "zf": summarize(q, zf), "mmse": summarize(q, mmse),
            })

    return {
        "seed": seed, "symbols": symbols, "db": list(DB), "rho": list(RHO),
        "awgn": awgn, "mimo": mimo,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--symbols", type=int, default=SYMBOLS, help="draws per stream")
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--output", type=Path, default=Path("radio.json"))
    args = parser.parse_args()
    if args.symbols < POINTS or args.seed < 0:
        parser.error(f"require --symbols >= {POINTS} and --seed >= 0")
    data = run(args.symbols, args.seed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(data, allow_nan=False, separators=(",", ":")), encoding="utf-8")
    print("rho  Eb/N0(dB)      ZF BER    MMSE BER")
    for row in data["mimo"]:
        print(f"{row['rho']:4.2f} {row['db']:9d}  {row['zf']['ber']:10.5g}  {row['mmse']['ber']:10.5g}")
    print(f"Saved {args.output}")


if __name__ == "__main__":
    main()
