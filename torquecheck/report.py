"""Text, JSON, and CSV output for check and summary."""
import csv
import io
import json


def _num(value, digits):
    return "" if value is None else "%.*f" % (digits, value)


def _rnd(value, digits):
    return None if value is None else round(value, digits)


def check_text(results):
    lines = []
    for r in results:
        lines.append("  ".join([
            r.trace_id, r.joint_id, "OK" if r.ok else "NOK",
            _num(r.final_torque, 2) + " Nm" if r.final_torque is not None else "- Nm",
            _num(r.final_angle, 1) + " deg" if r.final_angle is not None else "- deg",
            _num(r.gradient, 3) + " Nm/deg" if r.gradient is not None else "- Nm/deg",
            ",".join(r.codes) or "-"]))
    return "\n".join(lines) + ("\n" if lines else "")


def check_json(results):
    rows = [{
        "trace_id": r.trace_id, "joint_id": r.joint_id, "result": "OK" if r.ok else "NOK",
        "final_torque": _rnd(r.final_torque, 2), "final_angle": _rnd(r.final_angle, 1),
        "gradient": _rnd(r.gradient, 3), "codes": r.codes,
        "messages": [f.code + ": " + f.message for f in sorted(r.findings, key=lambda f: f.code)],
    } for r in results]
    n_ok = sum(1 for r in results if r.ok)
    doc = {"traces": rows, "counts": {"ok": n_ok, "nok": len(results) - n_ok}}
    return json.dumps(doc, sort_keys=True, indent=2) + "\n"


def check_csv(results):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["trace_id", "joint_id", "result", "final_torque", "final_angle", "gradient", "codes"])
    for r in results:
        writer.writerow([r.trace_id, r.joint_id, "OK" if r.ok else "NOK", _num(r.final_torque, 2),
                         _num(r.final_angle, 1), _num(r.gradient, 3), ";".join(r.codes)])
    return buf.getvalue()


SUMMARY_COLUMNS = ["joint", "n", "ok", "nok", "ok_%", "torque_mean", "torque_sd", "torque_min",
                   "torque_max", "angle_mean", "angle_sd", "cp", "cpk"]


def _summary_cells(row):
    return [row["joint"], str(row["n"]), str(row["ok"]), str(row["nok"]), "%.1f" % row["ok_pct"],
            _num(row["torque_mean"], 2), _num(row["torque_sd"], 3), _num(row["torque_min"], 2),
            _num(row["torque_max"], 2), _num(row["angle_mean"], 1), _num(row["angle_sd"], 2),
            _num(row["cp"], 2), _num(row["cpk"], 2)]


def summary_text(rows):
    table = [SUMMARY_COLUMNS] + [_summary_cells(r) for r in rows]
    widths = [max(len(line[i]) for line in table) for i in range(len(SUMMARY_COLUMNS))]
    lines = ["  ".join(cell.rjust(w) for cell, w in zip(line, widths)) for line in table]
    out = "\n".join(lines) + "\n"
    for r in rows:
        counts = " ".join("%s=%d" % kv for kv in r["codes"].items()) or "none"
        out += "%s codes: %s\n" % (r["joint"], counts)
        if r["capability_note"]:
            out += "%s cp, cpk: blank (%s)\n" % (r["joint"], r["capability_note"])
    return out


def summary_json(rows):
    clean = []
    for r in rows:
        item = dict(r)
        for key, digits in (("ok_pct", 1), ("torque_mean", 3), ("torque_sd", 4), ("torque_min", 2),
                            ("torque_max", 2), ("angle_mean", 2), ("angle_sd", 3), ("cp", 3),
                            ("cpk", 3)):
            item[key] = _rnd(item[key], digits)
        clean.append(item)
    return json.dumps({"joints": clean}, sort_keys=True, indent=2) + "\n"


def summary_csv(rows):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(SUMMARY_COLUMNS + ["codes"])
    for r in rows:
        writer.writerow(_summary_cells(r) + [";".join("%s:%d" % kv for kv in r["codes"].items())])
    return buf.getvalue()
