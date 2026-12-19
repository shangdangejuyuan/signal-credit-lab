"""A reproducible, fully synthetic credit policy backtest. Python 3.10+ and NumPy."""

import argparse
import json
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

import numpy as np

HORIZON = 90
GOOD, BAD = 100, -900
THRESHOLDS = tuple(i / 100 for i in range(1, 41))
# Last application day is inclusive. Even its label matures before the next split.
WINDOWS = {
    "train": ("2023-01-01", "2023-12-31", 12_000),
    "validation": ("2024-04-01", "2024-09-30", 4_000),
    "test": ("2025-01-01", "2025-06-30", 4_000),
}
AS_OF = "2025-09-30"
SQL = Path(__file__).with_name("features.sql")
SCHEMA = """
CREATE TABLE applications (
    id INTEGER PRIMARY KEY, customer INTEGER, day INTEGER, requested INTEGER
);
CREATE TABLE ledger (
    customer INTEGER, day INTEGER, available_day INTEGER,
    inflow INTEGER, outflow INTEGER, failed INTEGER,
    PRIMARY KEY (customer, day)
) WITHOUT ROWID;
"""


def ordinal(day):
    return date.fromisoformat(day).toordinal()


def sigmoid(x):
    return np.exp(-np.logaddexp(0.0, -x))


def generate(db, seed):
    """One application per fictional customer. Outcomes never enter the SQL feature store."""
    rng = np.random.default_rng(seed)
    db.executescript(SCHEMA)
    outcomes = []
    for period, (start, end, size) in enumerate(WINDOWS.values()):
        ids = np.arange(len(outcomes), len(outcomes) + size)
        days = rng.integers(ordinal(start), ordinal(end) + 1, size)
        stress = rng.normal(0.1 * period, 1, size)
        monthly = rng.lognormal(8.8, 0.4, size)
        requested = np.rint(monthly * np.exp(0.38 * stress + rng.normal(0, 0.55, size)))
        apps = np.column_stack((ids, ids, days, requested)).astype(int)
        db.executemany("INSERT INTO applications VALUES (?, ?, ?, ?)", apps.tolist())

        # Weekly cash-flow records include older and future entries as well as reporting delays.
        offsets = np.arange(-104, 24, 7)
        shape = (size, len(offsets))
        dates = days[:, None] + offsets
        available = dates + rng.integers(0, 10, shape)
        incoming = monthly[:, None] * rng.lognormal(0, 0.22, shape) / 4.33
        out_ratio = 0.8 * np.exp(0.13 * stress[:, None] + rng.normal(0, 0.25, shape))
        out_ratio *= np.where(offsets >= -30, np.exp(0.12 * stress[:, None]), 1.0)
        outgoing = incoming * out_ratio
        failed = rng.random(shape) < sigmoid(-2.9 + 0.9 * stress[:, None])
        ledger = np.column_stack((np.repeat(ids, len(offsets)), dates.ravel(),
                                  available.ravel(), incoming.ravel(), outgoing.ravel(),
                                  failed.ravel())).astype(int)
        db.executemany("INSERT INTO ledger VALUES (?, ?, ?, ?, ?, ?)", ledger.tolist())

        # Hidden cash-flow pressure drives risk. Add a modest temporal shift in base risk.
        pd = sigmoid(-2.8 + 1.25 * stress + 0.12 * period)
        outcomes.extend((rng.random(size) < pd).astype(int).tolist())
    return np.asarray(outcomes)


def features(db):
    cursor = db.execute(SQL.read_text(encoding="utf-8"))
    names = [col[0] for col in cursor.description[2:]]
    data = np.asarray(cursor.fetchall(), dtype=float)
    if not np.isfinite(data).all():
        raise ValueError("A complete history with positive inflows and outflows is required")
    return names, data[:, 0].astype(int), data[:, 1].astype(int), data[:, 2:]


def split_days(days):
    windows = list(WINDOWS.values())
    masks = {}
    for i, (name, (start, end, _)) in enumerate(WINDOWS.items()):
        cutoff = windows[i + 1][0] if i + 1 < len(windows) else AS_OF
        if ordinal(end) + HORIZON >= ordinal(cutoff):
            raise ValueError(f"Immature outcomes in {name}")
        masks[name] = (days >= ordinal(start)) & (days <= ordinal(end))
    return masks


def fit(x, y):
    """Ridge logistic regression via Newton updates. Only training rows are passed in."""
    center, scale = x.mean(axis=0), x.std(axis=0)
    scale[scale == 0] = 1.0
    design = np.column_stack((np.ones(len(y)), (x - center) / scale))
    weights = np.zeros(design.shape[1])
    ridge = np.diag([0.0] + [1.0] * x.shape[1])
    for _ in range(50):
        p = sigmoid(design @ weights)
        gradient = design.T @ (p - y) + ridge @ weights
        hessian = design.T @ (design * (p * (1 - p))[:, None]) + ridge
        step = np.linalg.solve(hessian, gradient)
        weights -= step
        if np.max(np.abs(step)) < 1e-9:
            return center, scale, weights
    raise RuntimeError("Logistic regression failed to converge")


def discrimination(y, p):
    """Trapezoidal ROC AUC and absolute KS, grouping equal scores before accumulation."""
    if not 0 < y.sum() < len(y):
        raise ValueError("AUC and KS require both outcome classes")
    order = np.argsort(-p, kind="stable")
    ends = np.r_[p[order][:-1] != p[order][1:], True]
    tpr = np.r_[0, np.cumsum(y[order])[ends] / y.sum()]
    fpr = np.r_[0, np.cumsum(1 - y[order])[ends] / (len(y) - y.sum())]
    auc = np.sum(np.diff(fpr) * (tpr[:-1] + tpr[1:]) / 2)
    return float(auc), float(np.max(np.abs(tpr - fpr)))


def policy(y, p, threshold):
    take = p <= threshold
    n, defaults = int(take.sum()), int(y[take].sum())
    return dict(threshold=threshold, approved=n, defaults=defaults,
                approval_rate=n / len(y), bad_rate=defaults / n if n else None,
                profit=GOOD * (n - defaults) + BAD * defaults)


def choose(curve):
    return max(curve, key=lambda row: (row["profit"], -row["threshold"]))["threshold"]


def describe(name, y):
    start, end, _ = WINDOWS[name]
    return dict(n=len(y), bad_rate=float(y.mean()), start=start, end=end)


def evaluate(name, y, p):
    auc, ks = discrimination(y, p)
    bins = np.array_split(np.argsort(p, kind="stable"), 10)
    deciles = [dict(bin=i, n=len(b), predicted=float(p[b].mean()), observed=float(y[b].mean()))
               for i, b in enumerate(bins, 1)]
    return dict(**describe(name, y), auc=auc, ks=ks, brier=float(np.mean((y - p) ** 2)),
                deciles=deciles, curve=[policy(y, p, t) for t in THRESHOLDS])


def run(seed=42):
    with closing(sqlite3.connect(":memory:")) as db:
        labels = generate(db, seed)
        names, ids, days, x = features(db)
    y = labels[ids]
    masks = split_days(days)
    train = masks["train"]
    center, scale, w = fit(x[train], y[train])

    def score(name):
        mask = masks[name]
        p = sigmoid(w[0] + ((x[mask] - center) / scale) @ w[1:])
        return evaluate(name, y[mask], p)

    validation = score("validation")
    frozen = choose(validation["curve"])
    test = score("test")
    coefficients = [dict(name=k, beta=float(beta), mean=float(mu), scale=float(sigma))
                    for k, beta, mu, sigma in zip(names, w[1:], center, scale)]
    return dict(seed=seed, horizon_days=HORIZON, as_of=AS_OF,
                economics=dict(good=GOOD, bad=BAD), selected_threshold=frozen,
                train=describe("train", y[train]), validation=validation, test=test,
                intercept=float(w[0]), coefficients=coefficients)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, help="Optional JSON output file")
    args = parser.parse_args()
    result = run(args.seed)
    t = result["selected_threshold"]
    test = result["test"]
    point = next(row for row in test["curve"] if row["threshold"] == t)
    print(f"Validation threshold {t:.0%} | Test AUC {test['auc']:.4f} | KS {test['ks']:.4f}")
    print(f"Approved {point['approved']} / {test['n']} | Defaults {point['defaults']} "
          f"| Synthetic profit {point['profit']:,}")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, allow_nan=False, separators=(",", ":")) + "\n",
                               encoding="utf-8")


if __name__ == "__main__":
    main()
