import json
import sqlite3
import unittest
from contextlib import closing
from unittest.mock import patch

import numpy as np

if __package__:
    from . import backtest as bt
else:
    import backtest as bt


class PointInTimeTests(unittest.TestCase):
    def test_boundaries_delayed_posting_and_customer_isolation(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript(bt.SCHEMA)
            db.execute("INSERT INTO applications VALUES (0, 1, 100, 50)")
            db.executemany("INSERT INTO ledger VALUES (?, ?, ?, ?, ?, ?)", [
                (1, 10, 11, 100, 20, 0),     # Include day -90.
                (1, 70, 71, 200, 80, 1),     # Include day -30 in recent activity.
                (1, 9, 9, 999, 999, 1),      # Too old.
                (1, 95, 100, 999, 999, 1),   # Posted on the day of application.
                (1, 100, 100, 999, 999, 1),  # Same day.
                (1, 101, 101, 999, 999, 1),  # Future.
                (2, 85, 86, 999, 999, 1),    # Different customer.
            ])
            _, _, _, x = bt.features(db)
            np.testing.assert_allclose(x, [[0.5, 1 / 3, 0.8, 0.5]])

    def test_missing_history_is_not_silently_scored(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript(bt.SCHEMA)
            db.execute("INSERT INTO applications VALUES (0, 1, 100, 50)")
            with self.assertRaises(ValueError):
                bt.features(db)

    def test_immature_test_labels_block_backtest(self):
        with patch.object(bt, "AS_OF", "2025-07-01"):
            with self.assertRaisesRegex(ValueError, "Immature"):
                bt.split_days(np.array([bt.ordinal("2025-06-30")]))


class MetricTests(unittest.TestCase):
    def test_auc_and_ks_with_ties(self):
        labels = np.array([0, 1, 0, 1])
        self.assertEqual(bt.discrimination(labels, np.ones(4)), (0.5, 0.0))
        self.assertEqual(bt.discrimination(labels, labels), (1.0, 1.0))
        scores = np.array([0.1, 0.4, 0.4, 0.9])
        self.assertEqual(bt.discrimination(labels, scores), (0.875, 0.5))
        with self.assertRaises(ValueError):
            bt.discrimination(np.zeros(4), scores)

    def test_threshold_boundary_and_empty_group(self):
        y = np.array([0, 1, 0])
        p = np.array([0.02, 0.09, 0.15])
        result = bt.policy(y, p, 0.09)
        self.assertEqual(result["approved"], 2)
        self.assertEqual(result["profit"], -800)
        self.assertEqual(result["bad_rate"], 0.5)
        self.assertIsNone(bt.policy(y, p, 0.01)["bad_rate"])

    def test_prefer_lower_threshold_at_equal_profit(self):
        curve = [{"profit": 100, "threshold": t} for t in [0.12, 0.09]]
        self.assertEqual(bt.choose(curve), 0.09)


class BacktestTests(unittest.TestCase):
    def test_only_validation_labels_drive_selection(self):
        # Override sizes for speed, keep the 90-day gaps and both classes.
        windows = {key: (start, end, 600) for key, (start, end, _) in bt.WINDOWS.items()}
        original_generate = bt.generate

        def flip_test_labels(db, seed):
            y = original_generate(db, seed)
            y[-600:] = 1 - y[-600:]
            return y

        with patch.object(bt, "WINDOWS", windows):
            a = bt.run()
            self.assertEqual(a, bt.run())
            with patch.object(bt, "generate", flip_test_labels):
                b = bt.run()
        self.assertEqual(a["coefficients"], b["coefficients"])
        self.assertEqual(a["validation"], b["validation"])
        self.assertEqual(a["selected_threshold"], b["selected_threshold"])
        self.assertNotEqual(a["test"]["auc"], b["test"]["auc"])
        json.dumps(a, allow_nan=False)
        for split in ("validation", "test"):
            group = a[split]
            self.assertEqual(sum(d["n"] for d in group["deciles"]), group["n"])
            self.assertTrue(np.all(np.diff([r["approved"] for r in group["curve"]]) >= 0))
            self.assertEqual(len(group["curve"]), 40)


if __name__ == "__main__":
    unittest.main()
