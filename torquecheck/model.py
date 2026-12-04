"""Data model for torque traces and joint windows."""
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

Sample = Tuple[float, float, float]  # (time_ms, angle_deg, torque_nm)


class InputError(Exception):
    """An input problem that stops the run (exit code 2)."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message

    def __str__(self):
        return "%s: %s" % (self.code, self.message)


@dataclass
class Trace:
    trace_id: str
    joint_id: str
    samples: List[Sample] = field(default_factory=list)


@dataclass
class Window:
    threshold_nm: float
    torque_min: float
    torque_max: float
    angle_min: float
    angle_max: float
    gradient_min: float
    gradient_max: float
    gradient_band: Tuple[float, float]
    early_peak_max_nm: Optional[float] = None
    drop_pct: float = 20.0
    rehit_angle_deg: float = 5.0


@dataclass
class Finding:
    code: str
    severity: str  # "error" or "warning"
    message: str


@dataclass
class Result:
    trace_id: str
    joint_id: str
    final_torque: Optional[float]
    final_angle: Optional[float]
    gradient: Optional[float]
    findings: List[Finding]

    @property
    def ok(self):
        return not any(f.severity == "error" for f in self.findings)

    @property
    def codes(self):
        return sorted(f.code for f in self.findings)
