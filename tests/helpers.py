"""Shared fixtures for the tests."""
import contextlib
import io
import tempfile
from pathlib import Path

from torquecheck.cli import main
from torquecheck.model import Trace, Window

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"


def window(**changes):
    values = dict(threshold_nm=2.0, torque_min=9.5, torque_max=10.5, angle_min=15.0, angle_max=40.0,
                  gradient_min=0.20, gradient_max=0.60, gradient_band=(0.5, 0.9))
    values.update(changes)
    return Window(**values)


def timed(points):
    """Turn (angle, torque) pairs into (time, angle, torque) samples."""
    return [(10.0 * i, a, t) for i, (a, t) in enumerate(points)]


def rundown(prev=0.3):
    return [(24.0 * i, prev) for i in range(31)]  # 0 to 720 deg


def ramp(final, k=0.4, prev=0.3, step=2.0):
    """Rundown, then a linear rise from 720 deg that stops at `final` Nm."""
    pts = rundown(prev)
    j = 1
    while prev + k * step * j < final:
        pts.append((720.0 + step * j, prev + k * step * j))
        j += 1
    pts.append((720.0 + (final - prev) / k, final))
    return pts


def worked_example():
    """The spec worked example: 2-degree samples, extra sample at 744.25 deg, 10.0 Nm."""
    return timed(ramp(10.0))


def trace(points, trace_id="T-X", joint_id="J1"):
    return Trace(trace_id, joint_id, timed(points) if len(points[0]) == 2 else points)


def write(folder, name, text):
    path = Path(folder) / name
    path.write_text(text, encoding="utf-8", newline="\n")
    return str(path)


def csv_text(points_by_trace):
    """points_by_trace: list of (trace_id, joint_id, [(angle, torque), ...])."""
    lines = ["trace_id,joint_id,time_ms,angle_deg,torque_nm"]
    for tid, jid, pts in points_by_trace:
        for i, (a, t) in enumerate(pts):
            lines.append("%s,%s,%d,%.2f,%.2f" % (tid, jid, 10 * i, a, t))
    return "\n".join(lines) + "\n"


def tmpdir():
    return tempfile.TemporaryDirectory()


def run(argv):
    """Run the CLI in process. Return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(argv)
        except SystemExit as exc:  # argparse exits with 2
            code = exc.code
    return code, out.getvalue(), err.getvalue()
