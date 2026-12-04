"""Command line: check, summary, plot."""
import argparse
import os
import sys

from . import report, rules, summary, svg
from .model import InputError
from .readers import check_joints, read_joints, read_traces


def _load(args):
    traces = read_traces(args.traces)
    windows = read_joints(args.joints)
    check_joints(traces, windows)
    return traces, windows, rules.evaluate_all(traces, windows)


def _check(args):
    traces, windows, results = _load(args)
    shown = [r for r in results if not r.ok] if args.only_nok else results
    out = {"text": report.check_text, "json": report.check_json, "csv": report.check_csv}[args.format]
    sys.stdout.write(out(shown))
    nok = sum(1 for r in results if not r.ok)
    print("%d traces, %d NOK" % (len(results), nok), file=sys.stderr)
    return 1 if nok else 0


def _summary(args):
    traces, windows, results = _load(args)
    rows = summary.summarize(results, windows)
    out = {"text": report.summary_text, "json": report.summary_json, "csv": report.summary_csv}[args.format]
    sys.stdout.write(out(rows))
    return 0


def _plot(args):
    traces, windows, results = _load(args)
    pairs = list(zip(traces, results))
    if args.trace:
        match = [(t, r) for t, r in pairs if t.trace_id == args.trace]
        if not match:
            raise InputError("TQ001", "trace %s not found" % args.trace)
        trace, result = match[0]
        text = svg.plot_trace(trace, windows[trace.joint_id], result)
    else:
        group = [(t, r) for t, r in pairs if t.joint_id == args.joint]
        if not group:
            raise InputError("TQ004", "joint %s has no traces" % args.joint)
        text = svg.plot_joint(args.joint, [t for t, _ in group], windows[args.joint],
                              [r for _, r in group])
    folder = os.path.dirname(args.out)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    print("plot written: " + args.out.replace("\\", "/"))
    return 0


def build_parser():
    parser = argparse.ArgumentParser(prog="torquecheck",
                                     description="Check torque-angle traces against joint windows.")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p):
        p.add_argument("traces", metavar="TRACES.csv")
        p.add_argument("--joints", required=True, metavar="JOINTS.json")

    p = sub.add_parser("check", help="OK / NOK per trace")
    common(p)
    p.add_argument("--format", choices=["text", "json", "csv"], default="text")
    p.add_argument("--only-nok", action="store_true")
    p.set_defaults(func=_check)

    p = sub.add_parser("summary", help="batch summary per joint")
    common(p)
    p.add_argument("--format", choices=["text", "json", "csv"], default="text")
    p.set_defaults(func=_summary)

    p = sub.add_parser("plot", help="SVG plot of one trace or one joint")
    common(p)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--trace", metavar="ID")
    group.add_argument("--joint", metavar="ID")
    p.add_argument("--out", required=True, metavar="OUT.svg")
    p.set_defaults(func=_plot)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except InputError as exc:
        print("error %s: %s" % (exc.code, exc.message), file=sys.stderr)
        return 2
