"""Oura Lab package.

The sync core pulls Oura API v2 collections into a local DuckDB file.
``stats`` holds small statistics. ``validate`` checks a brief and a canvas file.
``brief`` builds a deterministic brief from that warehouse.
``canvas`` stamps that brief into the chart template.
``coverage`` reports warehouse gaps. ``context`` builds a daily context view.
"""

__version__ = "0.0.0"
