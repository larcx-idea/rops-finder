#!/usr/bin/env python3
"""Check supplier websites listed in the guide (redirects, parking pages, dead sites); writes data/links.csv. See rops_finder/linkcheck.py."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rops_finder.linkcheck import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
