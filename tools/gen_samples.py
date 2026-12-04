"""Write the synthetic sample files: samples/traces.csv, joints.json, bad_joints.json.

Curve model: rundown at a prevailing torque, a linear rise at the joint stiffness from the
knee, a stop at the target torque, and a short relaxation tail. All data is synthetic.
The output is deterministic (random.Random(76)).
"""
import csv
import json
import random
from pathlib import Path

SAMPLES = Path(__file__).resolve().parent.parent / "samples"

JOINTS = {
    "J1": {"threshold_nm": 2.0, "torque_min": 9.5, "torque_max": 10.5,
           "angle_min": 15.0, "angle_max": 40.0, "gradient_min": 0.20, "gradient_max": 0.60,
           "gradient_band": [0.5, 0.9], "early_peak_max_nm": 1.5, "drop_pct": 20.0,
           "rehit_angle_deg": 5.0},
    # J2 is a soft joint: lower torque, more angle, lower gradient.
    "J2": {"threshold_nm": 1.0, "torque_min": 4.5, "torque_max": 5.5,
           "angle_min": 30.0, "angle_max": 80.0, "gradient_min": 0.06, "gradient_max": 0.15,
           "gradient_band": [0.5, 0.9], "early_peak_max_nm": 0.9, "drop_pct": 20.0,
           "rehit_angle_deg": 5.0},
}
BAD_JOINTS = {"J1": dict(JOINTS["J1"], torque_min=10.5, torque_max=9.5)}

RUNDOWN_STEP_DEG = 24.0
RUNDOWN_SAMPLES = 30  # angles 0 to 696 deg
RISE_START_DEG = 720.0
TAIL_FACTORS = (0.992, 0.985, 0.98, 0.977)


def noise(rng):
    """Torque noise: sd 0.02 Nm, clipped to 0.03 Nm."""
    return max(-0.03, min(0.03, rng.gauss(0.0, 0.02)))


def make_curve(rng, prev, k, target, step, pre, spike=None, reverse=None, fall=False):
    """Return a list of (phase, angle, torque). The rise passes `pre` Nm one grid step before the snug."""
    pts = []
    for i in range(RUNDOWN_SAMPLES):
        angle, torque = RUNDOWN_STEP_DEG * i, prev + noise(rng)
        if spike is not None and i == spike:
            torque = 1.8  # cross-thread spike below the snug threshold
        if reverse is not None and i == reverse:
            angle = RUNDOWN_STEP_DEG * (i - 1) - 3.0  # angle steps back
        pts.append(("rundown", angle, torque))
    knee = RISE_START_DEG + step - (pre - prev) / k
    j = 0
    while True:
        angle = RISE_START_DEG + step * j
        torque = prev + k * (angle - knee)
        if torque >= target:
            break
        pts.append(("rise", angle, max(prev, torque) + noise(rng)))
        j += 1
    final_angle = round(knee + (target - prev) / k, 2)
    pts.append(("rise", final_angle, target))
    if fall:
        # strip: torque falls 35 % while the angle keeps growing for 20 deg
        for i in range(1, 11):
            pts.append(("rise", final_angle + 2.0 * i, target * (1 - 0.35 * i / 10) + noise(rng)))
    else:
        for factor in TAIL_FACTORS:
            pts.append(("rise", final_angle, target * factor + noise(rng)))
    return pts


def make_rehit(rng, prev):
    """Joint already tight: torque goes from snug to final in 2 deg."""
    pts = [("rundown", RUNDOWN_STEP_DEG * i, prev + noise(rng)) for i in range(RUNDOWN_SAMPLES)]
    for angle, torque in ((720.0, 0.3), (721.0, 3.0), (722.0, 6.5), (723.0, 10.0)):
        pts.append(("rise", angle, torque))
    for factor in TAIL_FACTORS:
        pts.append(("rise", 723.0, 10.0 * factor + noise(rng)))
    return pts


def make_no_snug(rng, prev):
    """Torque never reaches the threshold: slow ramp to 1.6 Nm."""
    pts = [("rundown", RUNDOWN_STEP_DEG * i, prev + noise(rng)) for i in range(RUNDOWN_SAMPLES)]
    for j in range(7):
        pts.append(("rise", 720.0 + 2.0 * j, 0.3 + 1.3 * j / 6))
    for torque in (1.58, 1.56, 1.55, 1.54):
        pts.append(("rise", 732.0, torque))
    return pts


def rows_for(trace_id, joint_id, pts):
    out, time_ms = [], 0
    for phase, angle, torque in pts:
        out.append([trace_id, joint_id, time_ms, "%.2f" % angle, "%.2f" % max(0.0, torque)])
        time_ms += 20 if phase == "rundown" else 5
    return out


def build_all():
    rng = random.Random(76)
    rows = []
    for n in range(1, 61):
        trace_id = "T-%04d" % n
        if n <= 50:
            joint = "J1"
            prev = 0.3 + rng.uniform(-0.05, 0.05)
            k = rng.uniform(0.38, 0.42)
            target = round(max(9.7, min(10.3, rng.gauss(10.0, 0.12))), 2)
            args = dict(prev=prev, k=k, target=target, step=2.0, pre=1.3)
        else:
            joint = "J2"
            prev = 0.2 + rng.uniform(-0.03, 0.03)
            k = rng.uniform(0.09, 0.11)
            target = round(max(4.75, min(5.25, rng.gauss(5.0, 0.1))), 2)
            args = dict(prev=prev, k=k, target=target, step=4.0, pre=0.7)
        if trace_id == "T-0007":
            pts = make_curve(rng, spike=12, **args)
        elif trace_id == "T-0011":
            pts = make_curve(rng, **dict(args, k=0.12, target=10.0, step=6.5))
        elif trace_id == "T-0015":
            pts = make_curve(rng, **dict(args, k=0.40, target=10.9))
        elif trace_id == "T-0019":
            pts = make_curve(rng, fall=True, **dict(args, k=0.37, target=8.0))
        elif trace_id == "T-0023":
            pts = make_rehit(rng, prev)
        elif trace_id == "T-0027":
            pts = make_no_snug(rng, prev)
        elif trace_id == "T-0031":
            pts = make_curve(rng, reverse=10, **args)
        else:
            pts = make_curve(rng, **args)
        rows.extend(rows_for(trace_id, joint, pts))
    return rows


def main():
    SAMPLES.mkdir(exist_ok=True)
    with open(SAMPLES / "traces.csv", "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["trace_id", "joint_id", "time_ms", "angle_deg", "torque_nm"])
        writer.writerows(build_all())
    for name, data in (("joints.json", JOINTS), ("bad_joints.json", BAD_JOINTS)):
        with open(SAMPLES / name, "w", newline="\n", encoding="utf-8") as handle:
            handle.write(json.dumps(data, indent=2) + "\n")
    print("samples written: %s" % SAMPLES.name)


if __name__ == "__main__":
    main()
