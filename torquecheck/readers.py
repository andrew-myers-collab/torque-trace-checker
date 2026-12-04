"""Read trace CSV files and joint window JSON files."""
import csv
import json
import math

from .model import InputError, Trace, Window

TRACE_COLUMNS = ["trace_id", "joint_id", "time_ms", "angle_deg", "torque_nm"]
REQUIRED_KEYS = ["threshold_nm", "torque_min", "torque_max", "angle_min", "angle_max",
                 "gradient_min", "gradient_max", "gradient_band"]
OPTIONAL_KEYS = ["early_peak_max_nm", "drop_pct", "rehit_angle_deg"]


def _number(text, where):
    try:
        value = float(text)
    except (TypeError, ValueError):
        raise InputError("TQ001", "bad number %r at %s" % (text, where))
    if not math.isfinite(value):
        raise InputError("TQ001", "bad number %r at %s" % (text, where))
    return value


def read_traces(path):
    """Return a list of Trace objects in file order."""
    try:
        handle = open(path, newline="", encoding="utf-8")
    except OSError as exc:
        raise InputError("TQ001", "cannot read %s (%s)" % (path, exc.strerror))
    with handle:
        reader = csv.DictReader(handle)
        missing = [c for c in TRACE_COLUMNS if c not in (reader.fieldnames or [])]
        if missing:
            raise InputError("TQ001", "missing column(s): " + ", ".join(missing))
        traces = []
        seen = set()
        current = None
        for line_no, row in enumerate(reader, start=2):
            where = "line %d" % line_no
            tid, jid = row["trace_id"], row["joint_id"]
            if current is None or tid != current.trace_id:
                if tid in seen:
                    raise InputError("TQ001", "rows of trace %s are not together (%s)" % (tid, where))
                seen.add(tid)
                current = Trace(tid, jid)
                traces.append(current)
            elif jid != current.joint_id:
                raise InputError("TQ001", "trace %s has rows of two joints (%s)" % (tid, where))
            sample = (_number(row["time_ms"], where), _number(row["angle_deg"], where),
                      _number(row["torque_nm"], where))
            current.samples.append(sample)
    return traces


def _window(joint_id, data):
    if not isinstance(data, dict):
        raise InputError("TQ090", "joint %s is not an object" % joint_id)
    for key in REQUIRED_KEYS:
        if key not in data:
            raise InputError("TQ090", "joint %s: missing key %s" % (joint_id, key))
    values = {}
    for key in REQUIRED_KEYS + OPTIONAL_KEYS:
        if key not in data:
            continue
        value = data[key]
        if key == "gradient_band":
            ok = (isinstance(value, list) and len(value) == 2
                  and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value))
            if not ok:
                raise InputError("TQ090", "joint %s: gradient_band must be two numbers" % joint_id)
            values[key] = (float(value[0]), float(value[1]))
        else:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise InputError("TQ090", "joint %s: %s must be a number" % (joint_id, key))
            values[key] = float(value)
    window = Window(**values)
    for low, high in (("torque_min", "torque_max"), ("angle_min", "angle_max"),
                      ("gradient_min", "gradient_max")):
        if getattr(window, low) > getattr(window, high):
            raise InputError("TQ090", "joint %s: %s is greater than %s" % (joint_id, low, high))
    if window.gradient_band[0] > window.gradient_band[1]:
        raise InputError("TQ090", "joint %s: gradient_band low is greater than high" % joint_id)
    return window


def read_joints(path):
    """Return a dict of joint id to Window."""
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except OSError as exc:
        raise InputError("TQ090", "cannot read %s (%s)" % (path, exc.strerror))
    except ValueError as exc:
        raise InputError("TQ090", "%s is not valid JSON (%s)" % (path, exc))
    if not isinstance(data, dict) or not data:
        raise InputError("TQ090", "joints file must be a JSON object with at least one joint")
    return {joint_id: _window(joint_id, body) for joint_id, body in data.items()}


def check_joints(traces, windows):
    """Raise TQ004 when a trace names a joint that has no window."""
    for trace in traces:
        if trace.joint_id not in windows:
            raise InputError("TQ004", "trace %s: joint %s is not in the joints file"
                             % (trace.trace_id, trace.joint_id))
