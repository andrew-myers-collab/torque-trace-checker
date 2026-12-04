import unittest

from torquecheck import rules
from tests.helpers import ramp, rundown, timed, trace, window, worked_example
from torquecheck.model import Trace


def check(points, **changes):
    t = Trace("T", "J1", timed(points) if len(points[0]) == 2 else points)
    return rules.evaluate(t, window(**changes))


class RuleTests(unittest.TestCase):
    def test_worked_example_ok(self):
        r = rules.evaluate(Trace("T", "J1", worked_example()), window())
        self.assertTrue(r.ok)
        self.assertEqual(r.codes, [])

    def test_tq010_no_snug(self):
        r = check(ramp(1.5))
        self.assertEqual(r.codes, ["TQ010"])
        self.assertFalse(r.ok)

    def test_tq011_low_torque(self):
        self.assertEqual(check(ramp(9.0)).codes, ["TQ011"])

    def test_tq012_high_torque(self):
        self.assertEqual(check(ramp(11.0)).codes, ["TQ012"])

    def test_tq013_low_angle(self):
        # Steep joint: 8.1 deg from snug to final.
        self.assertEqual(check(ramp(10.0, k=0.8), gradient_max=1.0).codes, ["TQ013"])

    def test_tq014_high_angle(self):
        self.assertEqual(check(ramp(10.0, k=0.15), gradient_min=0.1).codes, ["TQ014"])

    def test_tq020_low_gradient(self):
        self.assertIn("TQ020", check(ramp(10.0, k=0.15)).codes)

    def test_tq021_high_gradient(self):
        self.assertIn("TQ021", check(ramp(10.0, k=0.8)).codes)

    def test_tq030_early_peak(self):
        # The last pre-snug sample of the ramp is 1.9 Nm; a limit of 1.95 passes it.
        self.assertEqual(check(ramp(10.0), early_peak_max_nm=1.95).codes, [])
        pts = ramp(10.0)
        pts[5] = (pts[5][0], 1.99)
        self.assertEqual(check(pts, early_peak_max_nm=1.95).codes, ["TQ030"])
        self.assertEqual(check(pts).codes, [])  # no limit: rule is off

    def test_tq031_torque_drop(self):
        pts = ramp(10.0) + [(746.0, 9.3), (748.0, 8.6), (750.0, 7.9), (752.0, 7.2)]
        r = check(pts)
        self.assertEqual(r.codes, ["TQ031"])
        self.assertEqual(r.final_torque, 10.0)

    def rehit(self, final=10.0):
        return rundown() + [(721.0, 3.0), (722.0, 6.5), (723.0, final), (723.0, final - 0.1)]

    def test_tq040_rehit_suppresses_tq013(self):
        r = check(self.rehit())
        self.assertEqual(r.codes, ["TQ022", "TQ040"])
        self.assertNotIn("TQ013", r.codes)
        self.assertEqual(r.final_angle, 2.0)

    def test_low_torque_rehit_is_not_tq040(self):
        r = check(self.rehit(final=6.0))
        self.assertIn("TQ013", r.codes)
        self.assertNotIn("TQ040", r.codes)

    def test_warnings_keep_trace_ok(self):
        pts = ramp(10.0)
        pts[3] = (pts[2][0] - 3.0, pts[3][1])  # angle steps back (TQ041)
        samples = timed(pts)
        samples[7] = (samples[6][0], samples[7][1], samples[7][2])  # time stops (TQ003)
        r = rules.evaluate(Trace("T", "J1", samples), window())
        self.assertEqual(r.codes, ["TQ003", "TQ041"])
        self.assertTrue(r.ok)


if __name__ == "__main__":
    unittest.main()
