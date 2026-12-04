"""Per-joint batch summary with Cp and Cpk of the final torque (sample indicators only)."""
import statistics
from collections import Counter

MIN_N = 25


def _mean_sd(values):
    if not values:
        return None, None
    mean = statistics.fmean(values)
    sd = statistics.stdev(values) if len(values) > 1 else None
    return mean, sd


def capability(mean, sd, n, torque_min, torque_max):
    """Return (cp, cpk, note). Cp and Cpk are None when n < 25 or sd is 0."""
    if n < MIN_N:
        return None, None, "n < 25"
    if sd is None or sd == 0:
        return None, None, "sd = 0"
    cp = (torque_max - torque_min) / (6 * sd)
    cpk = min(torque_max - mean, mean - torque_min) / (3 * sd)
    return cp, cpk, ""


def summarize(results, windows):
    """Return a list of dicts, one per joint, sorted by joint id."""
    by_joint = {}
    for r in results:
        by_joint.setdefault(r.joint_id, []).append(r)
    rows = []
    for joint_id in sorted(by_joint):
        group = by_joint[joint_id]
        window = windows[joint_id]
        torques = [r.final_torque for r in group if r.final_torque is not None]
        angles = [r.final_angle for r in group if r.final_angle is not None]
        t_mean, t_sd = _mean_sd(torques)
        a_mean, a_sd = _mean_sd(angles)
        cp, cpk, note = capability(t_mean, t_sd, len(torques), window.torque_min, window.torque_max)
        n_ok = sum(1 for r in group if r.ok)
        codes = Counter(code for r in group for code in r.codes)
        rows.append({
            "joint": joint_id, "n": len(group), "ok": n_ok, "nok": len(group) - n_ok,
            "ok_pct": 100.0 * n_ok / len(group),
            "torque_mean": t_mean, "torque_sd": t_sd,
            "torque_min": min(torques) if torques else None,
            "torque_max": max(torques) if torques else None,
            "angle_mean": a_mean, "angle_sd": a_sd,
            "cp": cp, "cpk": cpk, "capability_note": note,
            "codes": dict(sorted(codes.items())),
        })
    return rows
