import unittest

from torquecheck import summary
from torquecheck.model import Finding, Result
from tests.helpers import window


def res(tid, torque, angle=18.0, findings=(), joint="J1"):
    return Result(tid, joint, torque, angle, 0.4, list(findings))


def err(code):
    return Finding(code, "error", "x")


class SummaryTests(unittest.TestCase):
    def test_mean_and_sd(self):
        rows = summary.summarize([res("a", 9.9), res("b", 10.0), res("c", 10.1)], {"J1": window()})
        row = rows[0]
        self.assertAlmostEqual(row["torque_mean"], 10.0)
        self.assertAlmostEqual(row["torque_sd"], 0.1)
        self.assertEqual((row["torque_min"], row["torque_max"]), (9.9, 10.1))

    def test_cp_cpk_hand_vector(self):
        # 12 x 9.9, 12 x 10.1, 1 x 10.0: mean 10.0, sd 0.1 (sum of squares 0.24 over 24).
        values = [9.9] * 12 + [10.1] * 12 + [10.0]
        results = [res("t%d" % i, v) for i, v in enumerate(values)]
        row = summary.summarize(results, {"J1": window(torque_min=9.0, torque_max=10.6)})[0]
        self.assertAlmostEqual(row["cp"], 1.6 / 0.6)
        self.assertAlmostEqual(row["cpk"], 0.6 / 0.3)
        self.assertEqual(row["capability_note"], "")

    def test_small_n_blank(self):
        row = summary.summarize([res("t%d" % i, 10.0 + 0.01 * i) for i in range(24)], {"J1": window()})[0]
        self.assertIsNone(row["cp"])
        self.assertIsNone(row["cpk"])
        self.assertEqual(row["capability_note"], "n < 25")

    def test_zero_sd_blank(self):
        row = summary.summarize([res("t%d" % i, 10.0) for i in range(30)], {"J1": window()})[0]
        self.assertEqual(row["torque_sd"], 0.0)
        self.assertIsNone(row["cp"])
        self.assertEqual(row["capability_note"], "sd = 0")

    def test_code_counts_and_ok_percent(self):
        results = [res("a", 10.0), res("b", 9.0, findings=[err("TQ011")]),
                   res("c", 9.1, findings=[err("TQ011"), err("TQ031")]),
                   res("d", 10.0, findings=[Finding("TQ041", "warning", "x")])]
        row = summary.summarize(results, {"J1": window()})[0]
        self.assertEqual(row["codes"], {"TQ011": 2, "TQ031": 1, "TQ041": 1})
        self.assertEqual((row["n"], row["ok"], row["nok"]), (4, 2, 2))
        self.assertAlmostEqual(row["ok_pct"], 50.0)

    def test_joints_are_separate(self):
        results = [res("a", 10.0), res("b", 5.0, joint="J2")]
        windows = {"J1": window(), "J2": window(torque_min=4.5, torque_max=5.5)}
        rows = summary.summarize(results, windows)
        self.assertEqual([r["joint"] for r in rows], ["J1", "J2"])
        self.assertEqual(rows[1]["torque_mean"], 5.0)


if __name__ == "__main__":
    unittest.main()
