"""Ouvre Vigie avec des pages et des comptes inventés."""

import runpy
import sys
from pathlib import Path

sys.argv.append("--demo")
runpy.run_path(str(Path(__file__).with_name("Vigie.pyw")), run_name="__main__")
