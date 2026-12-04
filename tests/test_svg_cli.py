import csv
import importlib.util
import json
import unittest
import xml.etree.ElementTree as ET

from tests.helpers import ROOT, SAMPLES, run, tmpdir

TRACES = str(SAMPLES / "traces.csv")
JOINTS = str(SAMPLES / "joints.json")
SVG = "{http://www.w3.org/2000/svg}"

EXPECTED = {
    "T-0007": ["TQ030"], "T-0011": ["TQ014", "TQ020"], "T-0015": ["TQ012"],
    "T-0019": ["TQ011", "TQ031"], "T-0023": ["TQ022", "TQ040"], "T-0027": ["TQ010"],
    "T-0031": ["TQ041"],
}
NOK = {"T-0007", "T-0011", "T-0015", "T-0019", "T-0023", "T-0027"}


def plot(d, *selector):
    out = d + "/p.svg"
    code, _, err = run(["plot", TRACES, "--joints", JOINTS, *selector, "--out", out])
    assert code == 0, err
    with open(out, "rb") as handle:
        return handle.read()


class SvgTests(unittest.TestCase):
    def test_trace_plot_parses_with_window_and_threshold(self):
        with tmpdir() as d:
            root = ET.fromstring(plot(d, "--trace", "T-0011"))
        self.assertEqual(root.tag, SVG + "svg")
        window = [e for e in root.iter(SVG + "rect") if e.get("id") == "window"]
        line = [e for e in root.iter(SVG + "line") if e.get("id") == "threshold"]
        self.assertEqual(len(window), 1)
        self.assertEqual(len(line), 1)
        self.assertGreater(float(window[0].get("width")), 0)
        self.assertEqual(len(list(root.iter(SVG + "path"))), 1)

    def test_joint_overlay_has_one_path_per_trace(self):
        with tmpdir() as d:
            j1 = ET.fromstring(plot(d, "--joint", "J1"))
            j2 = ET.fromstring(plot(d, "--joint", "J2"))
        self.assertEqual(len(list(j1.iter(SVG + "path"))), 50)
        self.assertEqual(len(list(j2.iter(SVG + "path"))), 10)

    def test_plot_is_deterministic(self):
        with tmpdir() as d:
            self.assertEqual(plot(d, "--trace", "T-0019"), plot(d, "--trace", "T-0019"))
            self.assertEqual(plot(d, "--joint", "J1"), plot(d, "--joint", "J1"))

    def test_plot_unknown_trace_is_input_error(self):
        with tmpdir() as d:
            code, _, err = run(["plot", TRACES, "--joints", JOINTS, "--trace", "NOPE", "--out", d + "/x.svg"])
        self.assertEqual(code, 2)
        self.assertIn("TQ001", err)


class CliTests(unittest.TestCase):
    def test_samples_expected(self):
        code, out, _ = run(["check", TRACES, "--joints", JOINTS, "--format", "json"])
        self.assertEqual(code, 1)
        rows = {r["trace_id"]: r for r in json.loads(out)["traces"]}
        self.assertEqual(len(rows), 60)
        for tid, row in rows.items():
            self.assertEqual(row["codes"], EXPECTED.get(tid, []), tid)
            self.assertEqual(row["result"], "NOK" if tid in NOK else "OK", tid)

    def test_exit_1_on_samples_and_text_row(self):
        code, out, _ = run(["check", TRACES, "--joints", JOINTS, "--only-nok"])
        self.assertEqual(code, 1)
        lines = out.splitlines()
        self.assertEqual(len(lines), 6)
        self.assertTrue(lines[0].startswith("T-0007  J1  NOK  10.04 Nm  19.8 deg  0.39"))
        self.assertTrue(lines[0].endswith("Nm/deg  TQ030"))

    def test_exit_0_on_ok_only_subset(self):
        with open(TRACES, newline="") as handle:
            rows = [r for r in csv.reader(handle)]
        keep = [rows[0]] + [r for r in rows[1:] if r[0] not in NOK]
        with tmpdir() as d:
            path = d + "/ok.csv"
            with open(path, "w", newline="") as handle:
                csv.writer(handle, lineterminator="\n").writerows(keep)
            code, out, _ = run(["check", path, "--joints", JOINTS, "--only-nok"])
            code_all, out_all, _ = run(["check", path, "--joints", JOINTS])
        self.assertEqual((code, out), (0, ""))
        self.assertEqual(code_all, 0)
        self.assertEqual(len(out_all.splitlines()), 54)

    def test_exit_2_on_bad_joints(self):
        for cmd in ("check", "summary"):
            code, _, err = run([cmd, TRACES, "--joints", str(SAMPLES / "bad_joints.json")])
            self.assertEqual(code, 2)
            self.assertIn("TQ090", err)

    def test_exit_2_on_unknown_joint(self):
        with tmpdir() as d:
            path = d + "/j.json"
            with open(JOINTS) as handle:
                data = json.load(handle)
            del data["J2"]
            with open(path, "w") as handle:
                json.dump(data, handle)
            code, _, err = run(["check", TRACES, "--joints", path])
        self.assertEqual(code, 2)
        self.assertIn("TQ004", err)

    def test_json_keys_sorted(self):
        _, out, _ = run(["check", TRACES, "--joints", JOINTS, "--format", "json"])
        doc = json.loads(out)
        self.assertEqual(out, json.dumps(doc, sort_keys=True, indent=2) + "\n")
        self.assertEqual(doc["counts"], {"nok": 6, "ok": 54})
        self.assertEqual(sorted(doc["traces"][0]), sorted(
            ["trace_id", "joint_id", "result", "final_torque", "final_angle", "gradient", "codes", "messages"]))

    def test_check_csv(self):
        _, out, _ = run(["check", TRACES, "--joints", JOINTS, "--format", "csv", "--only-nok"])
        rows = list(csv.reader(out.splitlines()))
        self.assertEqual(rows[0][:3], ["trace_id", "joint_id", "result"])
        self.assertEqual(rows[2][-1], "TQ014;TQ020")

    def test_summary_formats(self):
        code, out, _ = run(["summary", TRACES, "--joints", JOINTS])
        self.assertEqual(code, 0)
        self.assertIn("J2 cp, cpk: blank (n < 25)", out)
        self.assertIn("TQ031=1", out)
        _, out, _ = run(["summary", TRACES, "--joints", JOINTS, "--format", "json"])
        joints = json.loads(out)["joints"]
        self.assertEqual([j["joint"] for j in joints], ["J1", "J2"])
        self.assertEqual(joints[0]["n"], 50)
        self.assertIsNone(joints[1]["cp"])
        _, out, _ = run(["summary", TRACES, "--joints", JOINTS, "--format", "csv"])
        self.assertEqual(len(out.splitlines()), 3)


class SampleGeneratorTests(unittest.TestCase):
    def test_committed_samples_match_generator(self):
        spec = importlib.util.spec_from_file_location("gen_samples", ROOT / "tools" / "gen_samples.py")
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        self.assertEqual(gen.build_all(), gen.build_all())
        with open(TRACES, newline="", encoding="utf-8") as handle:
            committed = list(csv.reader(handle))[1:]
        generated = [[str(c) for c in row] for row in gen.build_all()]
        self.assertEqual(committed, generated)


if __name__ == "__main__":
    unittest.main()
