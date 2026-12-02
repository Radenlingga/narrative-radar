#!/usr/bin/env python3
"""Convenience entry point.

Lets anyone run NarrativeRadar straight from a clone, without installing
the package first:

    python run.py report
    python run.py report --pages 3 --max-ohlcv 30
    python run.py report --skip-7d

Equivalent module form (after `pip install -e .` or with PYTHONPATH=src):
    python -m narrativaradar.cli report
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from narrativaradar.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
