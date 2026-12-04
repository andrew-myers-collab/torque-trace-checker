import json
import unittest

from torquecheck import readers, rules
from torquecheck.model import InputError
from tests.helpers import csv_text, ramp, rundown, tmpdir, window, write, trace

GOOD_JOINT = {"threshold_nm": 2.0, "torque_min": 9.5, "torque_max": 10.5, "angle_min": 15.0,
              "angle_max": 40.0, "gradient_min": 0.2, "gradient_max": 0.6, "gradient_band": [0.5, 0.9]}


def code_of(func, *args):
    with unittest.TestCase().assertRaises(InputError) as ctx:
        func(*args)
    return ctx.exception.code


class ReaderTests(unittest.TestCase):
    def test_read_traces(self):
        with tmpdir() as d:
            path = write(d, "t.csv", csv_text([("A", "J1", ramp(10.0)), ("B", "J2", ramp(9.0))]))
            traces = readers.read_traces(path)
        self.assertEqual([t.trace_id for t in traces], ["A", "B"])
        self.assertEqual([t.joint_id for t in traces], ["J1", "J2"])
        self.assertEqual(len(traces[0].samples), len(ramp(10.0)))
        self.assertEqual(traces[0].samples[1], (10.0, 24.0, 0.3))

    def test_rows_not_together(self):
        pts = ramp(10.0)
        with tmpdir() as d:
            path = write(d, "t.csv", csv_text([("A", "J1", pts), ("B", "J1", pts), ("A", "J1", pts)]))
            self.assertEqual(code_of(readers.read_traces, path), "TQ001")

    def test_two_joints_in_one_trace(self):
        text = csv_text([("A", "J1", ramp(10.0))]) + "A,J2,999,1.00,1.00\n"
        with tmpdir() as d:
            self.assertEqual(code_of(readers.read_traces, write(d, "t.csv", text)), "TQ001")

    def test_input_errors_tq001(self):
        with tmpdir() as d:
            self.assertEqual(code_of(readers.read_traces, d + "/missing.csv"), "TQ001")
            self.assertEqual(code_of(readers.read_traces, write(d, "a.csv", "trace_id,joint_id\nA,J1\n")), "TQ001")
            bad = "trace_id,joint_id,time_ms,angle_deg,torque_nm\nA,J1,0,x,1\n"
            self.assertEqual(code_of(readers.read_traces, write(d, "b.csv", bad)), "TQ001")

    def test_short_trace_is_tq002(self):
        short = trace([(0.0, 0.1)] * 9)
        result = rules.evaluate(short, window())
        self.assertEqual(result.codes, ["TQ002"])
        self.assertFalse(result.ok)

    def test_unknown_joint_is_tq004(self):
        with tmpdir() as d:
            path = write(d, "t.csv", csv_text([("A", "J9", ramp(10.0))]))
            traces = readers.read_traces(path)
        self.assertEqual(code_of(readers.check_joints, traces, {"J1": window()}), "TQ004")

    def test_joints_file_errors_tq090(self):
        cases = {
            "not json": "{nope",
            "not object": "[1, 2]",
            "empty": "{}",
            "missing key": json.dumps({"J1": {k: v for k, v in GOOD_JOINT.items() if k != "torque_max"}}),
            "min above max": json.dumps({"J1": dict(GOOD_JOINT, torque_min=11.0)}),
            "bad band": json.dumps({"J1": dict(GOOD_JOINT, gradient_band=[0.5])}),
            "text number": json.dumps({"J1": dict(GOOD_JOINT, angle_min="15")}),
        }
        with tmpdir() as d:
            for name, text in cases.items():
                with self.subTest(name):
                    self.assertEqual(code_of(readers.read_joints, write(d, "j.json", text)), "TQ090")
            self.assertEqual(code_of(readers.read_joints, d + "/none.json"), "TQ090")

    def test_joints_defaults(self):
        with tmpdir() as d:
            w = readers.read_joints(write(d, "j.json", json.dumps({"J1": GOOD_JOINT})))["J1"]
        self.assertEqual((w.drop_pct, w.rehit_angle_deg, w.early_peak_max_nm), (20.0, 5.0, None))
        self.assertEqual(w.gradient_band, (0.5, 0.9))


if __name__ == "__main__":
    unittest.main()
