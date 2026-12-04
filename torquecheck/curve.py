"""Curve features of one trace: snug, final point, gradient, early peak, drop, reverse."""
from dataclasses import dataclass
from typing import Optional

REVERSE_DEG = 1.0  # angle step back that counts as reverse rotation
DROP_ANGLE_DEG = 1.0  # angle growth after the running max that makes a drop count


@dataclass
class Features:
    peak: int
    final_torque: float
    snug: Optional[int]
    final_angle: Optional[float]
    gradient: Optional[float]
    early_peak: Optional[float]
    drop: bool
    reverse: bool


def peak_index(samples):
    """Index of the maximum torque. The last index wins a tie."""
    best = 0
    for i, sample in enumerate(samples):
        if sample[2] >= samples[best][2]:
            best = i
    return best


def snug_index(samples, threshold):
    """First index with torque at or above the threshold, or None."""
    for i, sample in enumerate(samples):
        if sample[2] >= threshold:
            return i
    return None


def gradient(samples, snug, peak, band):
    """Least-squares slope of torque on angle in the torque band, or None."""
    final = samples[peak][2]
    low, high = band[0] * final, band[1] * final
    pts = [(s[1], s[2]) for s in samples[snug:peak + 1] if low <= s[2] <= high]
    if len(pts) < 3:
        return None
    n = len(pts)
    mean_a = sum(p[0] for p in pts) / n
    mean_t = sum(p[1] for p in pts) / n
    sxx = sum((p[0] - mean_a) ** 2 for p in pts)
    if sxx == 0:
        return None
    return sum((p[0] - mean_a) * (p[1] - mean_t) for p in pts) / sxx


def early_peak(samples, snug):
    """Maximum torque before the snug index, or None when there is none."""
    if snug == 0:
        return None
    return max(s[2] for s in samples[:snug])


def has_drop(samples, snug, drop_pct):
    """True when torque falls by more than drop_pct while the angle still grows."""
    max_torque, max_angle = samples[snug][2], samples[snug][1]
    limit_factor = (100.0 - drop_pct) / 100.0
    for sample in samples[snug + 1:]:
        if sample[2] < max_torque * limit_factor and sample[1] > max_angle + DROP_ANGLE_DEG:
            return True
        if sample[2] > max_torque:
            max_torque, max_angle = sample[2], sample[1]
    return False


def has_reverse(samples):
    """True when the angle steps back by more than REVERSE_DEG."""
    return any(samples[i][1] < samples[i - 1][1] - REVERSE_DEG for i in range(1, len(samples)))


def time_increasing(samples):
    """True when time grows with every sample."""
    return all(samples[i][0] > samples[i - 1][0] for i in range(1, len(samples)))


def features(samples, window):
    """Compute all curve features of one trace. The samples must not be empty."""
    p = peak_index(samples)
    s = snug_index(samples, window.threshold_nm)
    base = dict(peak=p, final_torque=samples[p][2], reverse=has_reverse(samples))
    if s is None:
        return Features(snug=None, final_angle=None, gradient=None, early_peak=None,
                        drop=False, **base)
    return Features(
        snug=s,
        final_angle=samples[p][1] - samples[s][1],
        gradient=gradient(samples, s, p, window.gradient_band),
        early_peak=early_peak(samples, s),
        drop=has_drop(samples, s, window.drop_pct),
        **base)
