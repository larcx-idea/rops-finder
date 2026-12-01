"""ROPS Finder: an open, provenance-stamped copy of the Kentucky ROPS Guide.

The package rebuilds the dataset from Internet Archive (Wayback Machine)
captures of the guide, which went offline in 2026. See README.md.
"""

__version__ = "0.5.0"

SOURCE_NAME = "The Kentucky ROPS Guide (University of Kentucky, Southeast Center for Agricultural Health and Injury Prevention)"
USER_AGENT = f"rops-finder/{__version__} (+https://github.com/larcx-idea/rops-finder; polite archive fetcher)"

# The rebate program's public contact, as published on https://www.ropsr4u.org/ (checked 2026-11-30).
HOTLINE = "(877) 767-7748"
HOTLINE_URL = "https://www.ropsr4u.org/"
