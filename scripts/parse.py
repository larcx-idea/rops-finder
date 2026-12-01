#!/usr/bin/env python3
"""Parse the cached captures and write data/ (rops.csv, rops.json, rops-data.js, CHANGES.md ...).

See rops_finder/build.py and rops_finder/parse.py.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rops_finder.build import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
