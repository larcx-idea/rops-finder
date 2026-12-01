#!/usr/bin/env python3
"""Validate data/ against the JSON Schema and cross-file checks. See rops_finder/validate.py."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rops_finder.validate import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
