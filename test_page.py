"""Check the actual self-contained artifact, including the data shown in the UI."""
import json
import unittest
from pathlib import Path


class DemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).parent / "docs" / "index.html"
        cls.page = path.read_text(encoding="utf-8")
        marker = '<script id="dataset" type="application/json">'
        cls.data = json.loads(cls.page.split(marker, 1)[1].split("</script>", 1)[0])

    def test_offline_resources(self):
        self.assertNotIn("<script src=", self.page)
        self.assertNotIn('rel="stylesheet"', self.page)
        self.assertNotIn("__DATA__", self.page)
        for name in ["#radio", "#credit"]:
            self.assertIn(f'href="{name}"', self.page)

    def test_every_channel_setting(self):
        r = self.data["radio"]
        pairs = {(p["rho"], p["db"]) for p in r["mimo"]}
        self.assertEqual(pairs, {(v, d) for v in r["rho"] for d in r["db"]})
        self.assertEqual(len(pairs), len(r["mimo"]))
        for p in r["mimo"]:
            for k in ["mmse", "zf"]:
                self.assertAlmostEqual(p[k]["errors"] / p["bits"], p[k]["ber"])
                self.assertEqual(len(p[k]["points"]), 80)
            self.assertEqual([q for _, _, q in p["zf"]["points"]],
                             [q for _, _, q in p["mmse"]["points"]])

    def test_validation_policy_and_profit(self):
        c = self.data["credit"]
        selected = max(c["validation"]["curve"], key=lambda v: (v["profit"], -v["threshold"]))
        self.assertEqual(c["selected_threshold"], selected["threshold"])
        for name in ["validation", "test"]:
            sample = c[name]
            self.assertEqual(sum(b["n"] for b in sample["deciles"]), sample["n"])
            self.assertEqual([a["threshold"] for a in sample["curve"]], [i/100 for i in range(1, 41)])
            previous = 0
            for row in sample["curve"]:
                self.assertGreaterEqual(row["approved"], previous)
                previous = row["approved"]
                self.assertEqual(row["profit"], 100 * previous - 1000 * row["defaults"])
                self.assertAlmostEqual(row["approval_rate"], previous / sample["n"])
                if previous:
                    self.assertAlmostEqual(row["bad_rate"], row["defaults"] / previous)
                else:
                    self.assertIsNone(row["bad_rate"])


if __name__ == "__main__":
    unittest.main()
