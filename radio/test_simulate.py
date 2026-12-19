"""Receiver invariants and statistical checks against analytical special cases."""

import json
import math
import unittest

import numpy as np

if __package__:
    from . import simulate as sim
else:
    import simulate as sim


class ReceiverTests(unittest.TestCase):
    def test_qpsk_energy_and_gray_adjacency(self):
        x = sim.CONSTELLATION
        np.testing.assert_allclose(abs(x) ** 2, 1)
        self.assertEqual(sim.error_counts(x, x), 0)
        self.assertEqual(sim.error_counts(x, np.roll(x, 1)), 4)
        self.assertEqual(sim.error_counts(x, -x), 8)

    def test_channel_statistics(self):
        base = sim.complex_normal(np.random.default_rng(42), (30_000, 2, 2))
        for rho in sim.RHO:
            h = sim.correlated_channel(base, rho)
            np.testing.assert_allclose((abs(h) ** 2).mean(axis=0), 1, atol=0.025)
            corr = (h[..., 0].conj() * h[..., 1]).mean()
            self.assertLess(abs(corr - rho), 0.025)
        with self.assertRaises(ValueError):
            sim.correlated_channel(base, 1)

    def test_noiseless_recovery_and_identity_shrinkage(self):
        x = sim.CONSTELLATION.reshape(2, 2, 1)
        h = sim.complex_normal(np.random.default_rng(9), (2, 2, 2))
        for detector in sim.detect(h, h @ x, 0):
            np.testing.assert_allclose(detector, x, atol=1e-12)
        zf, mmse = sim.detect(np.broadcast_to(np.eye(2), h.shape), x, 0.5)
        np.testing.assert_allclose(zf, x)
        np.testing.assert_allclose(mmse, x / 1.5)

    def test_paired_scatter_and_reproducibility(self):
        data = sim.run(symbols=100, seed=2)
        self.assertEqual(data, sim.run(symbols=100, seed=2))
        self.assertEqual(json.loads(json.dumps(data, allow_nan=False)), data)
        self.assertEqual(len(data["mimo"]), len(sim.RHO) * len(sim.DB))
        for row in data["mimo"]:
            self.assertEqual(row["bits"], 400)
            for key in ("zf", "mmse"):
                record = row[key]
                self.assertEqual(len(record["points"]), sim.POINTS)
                self.assertAlmostEqual(record["ber"] * 400, float(record["errors"]))
            self.assertEqual(
                [p[2] for p in row["zf"]["points"]],
                [p[2] for p in row["mmse"]["points"]],
            )
        with self.assertRaises(ValueError):
            sim.run(symbols=10)

    def test_awgn_and_iid_rayleigh_zf(self):
        data = sim.run(symbols=12_000, seed=13)
        for row in data["awgn"]:
            # Use only points with enough expected errors for a normal approximation.
            gamma = 10 ** (row["db"] / 10)
            expected = math.erfc(math.sqrt(gamma)) / 2
            self.assertAlmostEqual(row["theory"], expected)
            if row["bits"] * expected > 20:
                se = math.sqrt(expected * (1 - expected) / row["bits"])
                self.assertLess(abs(row["ber"] - expected), 6 * se)
        for row in data["mimo"]:
            if row["rho"] == 0:
                gamma = 10 ** (row["db"] / 10)
                expected = 0.5 * (1 - math.sqrt(gamma / (1 + gamma)))
                # Four bits share a channel draw. Treat each draw as one observation.
                se_bound = math.sqrt(expected * (1 - expected) / data["symbols"])
                self.assertLess(abs(row["zf"]["ber"] - expected), 6 * se_bound)


if __name__ == "__main__":
    unittest.main()
