"""Run the three demo commands: check (NOK only), summary, plot."""
import os
import sys
from pathlib import Path

from torquecheck.cli import main

os.chdir(Path(__file__).resolve().parent)  # sample paths below are relative to this folder

COMMON = ["samples/traces.csv", "--joints", "samples/joints.json"]
STEPS = [
    (["check"] + COMMON + ["--only-nok"], (0, 1)),  # exit 1 means NOK traces found
    (["summary"] + COMMON, (0,)),
    (["plot"] + COMMON + ["--trace", "T-0011", "--out", "out/T-0011.svg"], (0,)),
]

for argv, allowed in STEPS:
    code = main(argv)
    if code not in allowed:
        sys.exit("demo step failed: %s (exit %d)" % (argv[0], code))
