import unittest

from torquecheck import curve
from tests.helpers import rundown, timed, window, worked_example


class CurveTests(unittest.TestCase):
    def test_worked_example(self):
        s = worked_example()
        f = curve.features(s, window())
        self.assertEqual(s[f.snug][1], 726.0)
        self.assertAlmostEqual(s[f.snug][2], 2.7)
        self.assertEqual(f.final_torque, 10.0)
        self.assertEqual(s[f.peak][1], 744.25)
        self.assertAlmostEqual(f.final_angle, 18.25)
        self.assertAlmostEqual(f.gradient, 0.4, places=6)

    def test_tied_peak_uses_last(self):
        s = timed([(0, 0.0), (1, 5.0), (2, 5.0), (3, 4.0)])
        self.assertEqual(curve.peak_index(s), 2)

    def test_gradient_band_filter(self):
        # Points below 50 % and above 90 % of the final torque must not enter the fit.
        s = timed([(10, 2.0), (11, 3.0), (20, 5.0), (22, 6.0), (24, 7.0), (26, 8.0), (28, 9.5), (30, 10.0)])
        self.assertAlmostEqual(curve.gradient(s, 0, 7, (0.5, 0.9)), 0.5)

    def test_gradient_needs_three_points(self):
        s = timed([(10, 2.0), (20, 5.0), (22, 6.0), (30, 10.0)])
        self.assertIsNone(curve.gradient(s, 0, 3, (0.5, 0.9)))

    def test_early_peak_window_ends_at_snug(self):
        s = timed([(0, 0.2), (1, 1.0), (2, 0.4), (3, 2.0), (4, 5.0), (5, 9.9)])
        f = curve.features(s, window(threshold_nm=2.0))
        self.assertEqual(f.snug, 3)
        self.assertEqual(f.early_peak, 1.0)

    def base_to_snug(self):
        return [(0, 0.3), (10, 0.3), (20, 0.3), (30, 0.3), (80, 2.0), (90, 6.0), (100, 10.0)]

    def test_drop_threshold(self):
        # M = 10.0, drop_pct 20: exactly 8.0 does not fire, 7.9 fires.
        for torque, expected in ((8.0, False), (7.9, True)):
            with self.subTest(torque=torque):
                s = timed(self.base_to_snug() + [(105, torque)])
                self.assertEqual(curve.has_drop(s, 4, 20.0), expected)

    def test_relaxation_tail_does_not_fire(self):
        s = timed(self.base_to_snug() + [(100, 9.0), (100, 7.0), (100.5, 6.0)])
        self.assertFalse(curve.has_drop(s, 4, 20.0))

    def test_reverse_rotation_threshold(self):
        ok = timed([(0, 0), (10, 0), (9.0, 0)])  # step back of exactly 1.0 deg
        bad = timed([(0, 0), (10, 0), (8.5, 0)])
        self.assertFalse(curve.has_reverse(ok))
        self.assertTrue(curve.has_reverse(bad))

    def test_time_increasing(self):
        self.assertTrue(curve.time_increasing([(0, 0, 0), (1, 0, 0), (2, 0, 0)]))
        self.assertFalse(curve.time_increasing([(0, 0, 0), (1, 0, 0), (1, 0, 0)]))

    def test_no_snug_has_no_curve_features(self):
        s = timed(rundown())
        f = curve.features(s, window())
        self.assertIsNone(f.snug)
        self.assertIsNone(f.final_angle)
        self.assertIsNone(f.gradient)


if __name__ == "__main__":
    unittest.main()
