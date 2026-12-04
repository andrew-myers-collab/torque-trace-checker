# torque-trace-checker

[![ci](https://github.com/andrew-myers-collab/torque-trace-checker/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/torque-trace-checker/actions/workflows/ci.yml)

A fastening tool can report "OK" on final torque alone while the torque-angle curve shows a cross-thread, a missing washer, a stripped thread, or a re-hit of a joint that was already tight. This tool reads torque and angle traces, checks each one against a pass window per joint (final torque, final angle, gradient, early peak, torque drop, re-hit), and prints an OK / NOK result per trace, a batch summary per joint, and an SVG plot of the curve with its windows. Python 3, standard library only.

## Quick start

```
python demo.py
```

The demo runs `check --only-nok`, `summary`, and `plot --trace T-0011` on the synthetic samples. To run the commands yourself:

```
python -m torquecheck check   samples/traces.csv --joints samples/joints.json [--format text|json|csv] [--only-nok]
python -m torquecheck summary samples/traces.csv --joints samples/joints.json [--format text|json|csv]
python -m torquecheck plot    samples/traces.csv --joints samples/joints.json (--trace ID | --joint ID) --out out/plot.svg
python -m unittest discover -s tests -t .
```

Exit codes: `check` returns 0 when all traces are OK, 1 when at least one is NOK, and 2 for an input error (TQ001, TQ004, TQ090). `summary` and `plot` return 0 or 2. `check` writes a count line (`60 traces, 6 NOK`) to stderr.

## Input files

`traces.csv` has one row per sample. Rows of one trace stay together, in time order. Angle is the cumulative tool angle from the start of the run. Each trace needs at least 10 samples.

```
trace_id,joint_id,time_ms,angle_deg,torque_nm
T-0001,J1,0,0.00,0.30
T-0001,J1,20,24.00,0.27
```

`joints.json` holds one window per joint. All keys are required except `drop_pct` (default 20), `rehit_angle_deg` (default 5), and `early_peak_max_nm` (default: rule TQ030 is off).

```
{"J1": {"threshold_nm": 2.0, "torque_min": 9.5, "torque_max": 10.5,
        "angle_min": 15.0, "angle_max": 40.0, "gradient_min": 0.20, "gradient_max": 0.60,
        "gradient_band": [0.5, 0.9], "early_peak_max_nm": 1.5, "drop_pct": 20.0,
        "rehit_angle_deg": 5.0}}
```

## Curve features

```
torque
  Tf |                     p  <- final point (peak)
     |                  .-'
     |               .-'   <- gradient: slope fitted inside the
     |            .-'         band 0.5 Tf to 0.9 Tf, from s to p
 thr |- - - - - s'  - - - -   snug s: first sample >= threshold
     | ~~~~~~~~~   <- early peak: max torque before s (rundown)
     +-----------+------+---> angle
                 s<-Af->p      Af = angle[p] - angle[s]
```

1. Final point `p` is the index of the maximum torque (the last index wins a tie). Final torque `Tf` is the torque at `p`.
2. Snug index `s` is the first sample with torque at or above `threshold_nm`. If there is none, the trace gets TQ010 and no other curve rule runs.
3. Final angle `Af` is `angle[p] - angle[s]`.
4. Gradient is the least-squares slope of torque on angle over samples from `s` to `p` whose torque is in `[band_low x Tf, band_high x Tf]`. Fewer than 3 samples give no gradient (TQ022).
5. Early peak is the maximum torque over samples before `s`. This includes the last samples of the rise just before the snug point, so a slow rise through the band between the early-peak limit and the threshold can trip TQ030.
6. Torque drop: after `s`, track the running maximum `M` at angle `aM`. A sample with torque below `M x (1 - drop_pct/100)` and angle more than 1.0 deg past `aM` is a drop. The relaxation tail after the stop has no angle growth and does not fire.
7. Reverse rotation: any angle step back of more than 1.0 deg.

## Rules

Each code fires at most once per trace. Any error makes the trace NOK. The causes below are possibilities, not diagnoses.

| Code | Severity | Condition | Possible cause |
|---|---|---|---|
| TQ001 | input error | file or column missing, bad number, rows not together, trace with two joints | export problem |
| TQ002 | error | fewer than 10 samples | short or cut-off run |
| TQ003 | warning | time not increasing | logging problem |
| TQ004 | input error | joint not in `joints.json` | wrong joint id |
| TQ010 | error | threshold never reached | no joint engagement, wrong threshold |
| TQ011 | error | `Tf` < `torque_min` | stopped early, slip, strip |
| TQ012 | error | `Tf` > `torque_max` | overshoot |
| TQ013 | error | `Af` < `angle_min` | hard joint, debris |
| TQ014 | error | `Af` > `angle_max` | soft joint, missing part, yield |
| TQ020 | error | gradient < `gradient_min` | missing washer, soft joint |
| TQ021 | error | gradient > `gradient_max` | hard joint, burr |
| TQ022 | warning | gradient not computable | very short rise through the band |
| TQ030 | error | early peak > `early_peak_max_nm` | cross-thread, prevailing torque |
| TQ031 | error | torque drop | thread strip, slip |
| TQ040 | error | `Af` < `rehit_angle_deg` and `Tf` >= `torque_min` (TQ013 does not fire) | re-hit of a tight joint |
| TQ041 | warning | reverse rotation | tool backed off |
| TQ090 | input error | joints file not valid JSON, key missing, or min > max | window setup error |

## Summary and capability formulas

For each joint, over all traces that have a final torque: mean and sample standard deviation `sd` (`statistics.stdev`) of final torque, and mean and sd of final angle (traces with a snug point).

```
Cp  = (torque_max - torque_min) / (6 sd)
Cpk = min(torque_max - mean, mean - torque_min) / (3 sd)
```

Cp and Cpk are blank when n < 25 or sd = 0. They describe the sample only. They are not a process capability claim. NOK traces are included, so an outlier raises sd and lowers both indices; in the sample data the J1 values show this.

## Sample output

`python demo.py` on the synthetic samples (60 traces: 50 for J1, 10 for J2):

```
T-0007  J1  NOK  10.04 Nm  19.8 deg  0.398 Nm/deg  TQ030
T-0011  J1  NOK  10.00 Nm  66.0 deg  0.121 Nm/deg  TQ014,TQ020
T-0015  J1  NOK  10.90 Nm  22.0 deg  0.401 Nm/deg  TQ012
T-0019  J1  NOK  8.00 Nm  16.1 deg  0.373 Nm/deg  TQ011,TQ031
T-0023  J1  NOK  10.00 Nm  2.0 deg  - Nm/deg  TQ022,TQ040
T-0027  J1  NOK  1.60 Nm  - deg  - Nm/deg  TQ010
joint   n  ok  nok   ok_%  torque_mean  torque_sd  torque_min  torque_max  angle_mean  angle_sd    cp   cpk
   J1  50  44    6   88.0         9.81      1.232        1.60       10.90        20.3      7.19  0.14  0.09
   J2  10  10    0  100.0         5.02      0.100        4.92        5.20        39.1      2.12            
J1 codes: TQ010=1 TQ011=1 TQ012=1 TQ014=1 TQ020=1 TQ022=1 TQ030=1 TQ031=1 TQ040=1 TQ041=1
J2 codes: none
J2 cp, cpk: blank (n < 25)
plot written: out/T-0011.svg
```

`T-0031` has a reverse angle step (TQ041, a warning), so it stays OK. Plot of `T-0011` (missing washer: low gradient, high angle). The green box is the final angle and final torque window. The dashed blue line is the snug threshold. The final point sits far right of the window.

![T-0011 torque-angle plot](docs/T-0011.svg)

`plot --joint J1` overlays all traces of a joint ([docs/J1.svg](docs/J1.svg)); NOK traces are red.

## Design notes

- Angle is measured from snug, not from the start of the run. Rundown angle depends on thread length and start position, so it says nothing about the joint. Angle from the snug point is comparable between runs.
- The gradient uses a least-squares fit inside a torque band. Two-point slopes depend on noise at the end points. The band skips the snug knee and the end of the run, where the curve bends.
- Rules read the curve only. They do not use time, so a slow or fast tool does not change a result.
- Standard library only. The SVG is plain text with fixed number formats, so equal input gives equal bytes.
- The sample generator (`tools/gen_samples.py`, `random.Random(76)`) plants one fault per trace. Test `test_samples_expected` holds the exact codes per trace.

## Limits

Not in scope: live tool or controller connection; vendor export formats; multi-stage and yield-point tightening strategies; clamp load or friction calculations; torque-rate or tool performance tests; statistical process control charts over time; time-based windows; automatic window setting from good parts; HTML report; image formats other than SVG.

If no snug point exists, the plot aligns the trace at its final point. The tool reports codes and numbers only. It does not say a joint is safe.

## References

- ISO 5393:2017, Rotary tools for threaded fasteners - Performance test method (Edition 3). Terms for torque, angle, and joint rate. This tool does not run the ISO 5393 test.
- W3C SVG 1.1 (Second Edition), 2011.

All data is synthetic. The tool checks curves against the windows you give it; it does not set windows or prove a joint is good.
