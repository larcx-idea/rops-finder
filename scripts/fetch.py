#!/usr/bin/env python3
"""Download archived Kentucky ROPS Guide pages (Wayback Machine) into ./cache. See rops_finder/fetch.py."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rops_finder.fetch import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
