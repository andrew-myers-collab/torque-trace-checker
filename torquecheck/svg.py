"""SVG plots of torque-angle curves with the pass window. Output is deterministic."""
import math
from xml.sax.saxutils import escape, quoteattr

from . import curve

W, H = 800, 480
LEFT, RIGHT, TOP, BOTTOM = 70, 20, 40, 55
PLOT_W, PLOT_H = W - LEFT - RIGHT, H - TOP - BOTTOM
LEAD_DEG = 10.0  # angle shown before the snug point


def _offset(samples, window):
    """Angle that maps to x = 0: the snug point, or the peak when there is no snug."""
    snug = curve.snug_index(samples, window.threshold_nm)
    if snug is not None:
        return samples[snug][1], True
    return samples[curve.peak_index(samples)][1], False


def _points(samples, window):
    offset, _ = _offset(samples, window)
    return [(s[1] - offset, s[2]) for s in samples]


def _nice_step(span):
    raw = span / 8.0
    mag = 10 ** math.floor(math.log10(raw))
    for mult in (1, 2, 5, 10):
        if raw <= mult * mag:
            return mult * mag
    return 10 * mag


def _ticks(low, high):
    step = _nice_step(high - low)
    value = math.ceil(low / step) * step
    out = []
    while value <= high + 1e-9:
        out.append(round(value, 6))
        value += step
    return out


def _render(title, window, curves, x_note):
    """curves: list of (id, points, is_ok)."""
    xmax_data = max([p[0] for _, pts, _ in curves for p in pts] + [0.0])
    ymax_data = max([p[1] for _, pts, _ in curves for p in pts] + [0.0])
    xmin = -LEAD_DEG
    xmax = max(window.angle_max * 1.15, xmax_data * 1.05)
    ymax = max(window.torque_max * 1.15, ymax_data * 1.05)

    def sx(x):
        return LEFT + (x - xmin) / (xmax - xmin) * PLOT_W

    def sy(y):
        return TOP + PLOT_H - y / ymax * PLOT_H

    out = []
    add = out.append
    add('<?xml version="1.0" encoding="UTF-8"?>')
    add('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" '
        'font-family="sans-serif" font-size="12">' % (W, H, W, H))
    add('<rect x="0" y="0" width="%d" height="%d" fill="#ffffff"/>' % (W, H))
    add('<text x="%d" y="24" font-size="15">%s</text>' % (LEFT, escape(title)))
    # pass window: final angle and final torque limits
    add('<rect id="window" x="%.2f" y="%.2f" width="%.2f" height="%.2f" fill="#2e7d32" '
        'fill-opacity="0.15" stroke="#2e7d32" stroke-dasharray="4 3"/>'
        % (sx(window.angle_min), sy(window.torque_max),
           sx(window.angle_max) - sx(window.angle_min), sy(window.torque_min) - sy(window.torque_max)))
    for x in _ticks(xmin, xmax):
        add('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="#dddddd"/>'
            % (sx(x), TOP, sx(x), TOP + PLOT_H))
        add('<text x="%.2f" y="%.2f" text-anchor="middle">%g</text>' % (sx(x), TOP + PLOT_H + 16, x))
    for y in _ticks(0.0, ymax):
        add('<line x1="%d" y1="%.2f" x2="%d" y2="%.2f" stroke="#dddddd"/>'
            % (LEFT, sy(y), LEFT + PLOT_W, sy(y)))
        add('<text x="%d" y="%.2f" text-anchor="end">%g</text>' % (LEFT - 6, sy(y) + 4, y))
    add('<rect x="%d" y="%d" width="%d" height="%d" fill="none" stroke="#333333"/>'
        % (LEFT, TOP, PLOT_W, PLOT_H))
    add('<line id="threshold" x1="%d" y1="%.2f" x2="%d" y2="%.2f" stroke="#1565c0" '
        'stroke-dasharray="6 3"/>' % (LEFT, sy(window.threshold_nm), LEFT + PLOT_W, sy(window.threshold_nm)))
    add('<text x="%d" y="%.2f" fill="#1565c0">snug threshold %g Nm</text>'
        % (LEFT + 6, sy(window.threshold_nm) - 4, window.threshold_nm))
    for cid, pts, is_ok in curves:
        shown = [p for p in pts if xmin <= p[0] <= xmax]
        if not shown:
            continue
        d = " ".join("%s%.2f,%.2f" % ("M" if i == 0 else "L", sx(p[0]), sy(p[1]))
                     for i, p in enumerate(shown))
        color = "#455a64" if is_ok else "#c62828"
        add('<path class="curve %s" id=%s d="%s" fill="none" stroke="%s" stroke-width="%s"/>'
            % ("ok" if is_ok else "nok", quoteattr("curve-" + cid), d, color,
               "1" if len(curves) > 1 else "2"))
    add('<text x="%.2f" y="%d" text-anchor="middle">angle from snug (deg)%s</text>'
        % (LEFT + PLOT_W / 2, H - 12, escape(x_note)))
    add('<text transform="rotate(-90 16 %.2f)" x="16" y="%.2f" text-anchor="middle">torque (Nm)</text>'
        % (TOP + PLOT_H / 2, TOP + PLOT_H / 2))
    add('</svg>')
    return "\n".join(out) + "\n"


def plot_trace(trace, window, result):
    """SVG for one trace."""
    _, has_snug = _offset(trace.samples, window)
    note = "" if has_snug else "; no snug, 0 = final point"
    title = "%s (%s) %s" % (trace.trace_id, trace.joint_id, "OK" if result.ok else "NOK " + ",".join(result.codes))
    return _render(title, window, [(trace.trace_id, _points(trace.samples, window), result.ok)], note)


def plot_joint(joint_id, traces, window, results):
    """SVG overlay of all traces of one joint. Each trace is one path."""
    curves = [(t.trace_id, _points(t.samples, window), r.ok) for t, r in zip(traces, results)]
    title = "joint %s: %d traces (red = NOK)" % (joint_id, len(curves))
    return _render(title, window, curves, "; traces without snug are aligned at the final point")
