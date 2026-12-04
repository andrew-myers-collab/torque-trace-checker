"""Rules: turn curve features and a window into findings for one trace."""
from . import curve
from .model import Finding, Result

MIN_SAMPLES = 10

# Message text per code. Causes are possibilities, never a diagnosis.
TEXT = {
    "TQ002": "fewer than 10 samples",
    "TQ003": "time is not increasing",
    "TQ010": "threshold never reached (no snug)",
    "TQ011": "low torque",
    "TQ012": "high torque",
    "TQ013": "low angle",
    "TQ014": "high angle",
    "TQ020": "low gradient",
    "TQ021": "high gradient",
    "TQ022": "gradient not computable (fewer than 3 samples in the band)",
    "TQ030": "torque before snug; possible cross-thread or prevailing torque",
    "TQ031": "torque drop; possible thread strip or slip",
    "TQ040": "re-hit of a tight joint",
    "TQ041": "reverse rotation",
}
WARNINGS = {"TQ003", "TQ022", "TQ041"}


def _finding(code, detail=""):
    severity = "warning" if code in WARNINGS else "error"
    return Finding(code, severity, TEXT[code] + (" (%s)" % detail if detail else ""))


def evaluate(trace, window):
    """Check one trace against one window. Each code fires at most once."""
    samples = trace.samples
    found = []
    if len(samples) < MIN_SAMPLES:
        found.append(_finding("TQ002", "%d samples" % len(samples)))
        peak = curve.peak_index(samples) if samples else None
        final = samples[peak][2] if samples else None
        return Result(trace.trace_id, trace.joint_id, final, None, None, found)

    if not curve.time_increasing(samples):
        found.append(_finding("TQ003"))
    feat = curve.features(samples, window)
    if feat.reverse:
        found.append(_finding("TQ041"))
    if feat.snug is None:
        found.append(_finding("TQ010", "peak %.2f Nm, threshold %.2f Nm"
                              % (feat.final_torque, window.threshold_nm)))
        return Result(trace.trace_id, trace.joint_id, feat.final_torque, None, None, found)

    tf, af, grad = feat.final_torque, feat.final_angle, feat.gradient
    if tf < window.torque_min:
        found.append(_finding("TQ011", "%.2f < %.2f Nm" % (tf, window.torque_min)))
    if tf > window.torque_max:
        found.append(_finding("TQ012", "%.2f > %.2f Nm" % (tf, window.torque_max)))
    rehit = af < window.rehit_angle_deg and tf >= window.torque_min
    if rehit:
        found.append(_finding("TQ040", "angle %.1f < %.1f deg" % (af, window.rehit_angle_deg)))
    elif af < window.angle_min:
        found.append(_finding("TQ013", "%.1f < %.1f deg" % (af, window.angle_min)))
    if af > window.angle_max:
        found.append(_finding("TQ014", "%.1f > %.1f deg" % (af, window.angle_max)))
    if grad is None:
        found.append(_finding("TQ022"))
    else:
        if grad < window.gradient_min:
            found.append(_finding("TQ020", "%.3f < %.3f Nm/deg" % (grad, window.gradient_min)))
        if grad > window.gradient_max:
            found.append(_finding("TQ021", "%.3f > %.3f Nm/deg" % (grad, window.gradient_max)))
    limit = window.early_peak_max_nm
    if limit is not None and feat.early_peak is not None and feat.early_peak > limit:
        found.append(_finding("TQ030", "%.2f > %.2f Nm" % (feat.early_peak, limit)))
    if feat.drop:
        found.append(_finding("TQ031"))
    return Result(trace.trace_id, trace.joint_id, tf, af, grad, found)


def evaluate_all(traces, windows):
    """Evaluate every trace with the window of its joint."""
    return [evaluate(t, windows[t.joint_id]) for t in traces]
