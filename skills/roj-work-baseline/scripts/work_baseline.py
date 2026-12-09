#!/usr/bin/env python3
"""roj-work-baseline: bring the baseline's rules to a Bitbucket, Bamboo and Copilot work project.

Run `python3 work_baseline.py --help`. Python 3.9 or newer, standard library only.
"""
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))

from worklib.cli import main

sys.exit(main(sys.argv[1:]))
