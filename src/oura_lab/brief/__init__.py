"""Deterministic brief built from the local warehouse.

The engine reads DuckDB, writes a brief JSON object, and does not call a
model or the network. Charts are not part of this package. Forecasts and
habit tests are.
"""

from oura_lab.brief.assemble import generate_brief
from oura_lab.brief.config import AnalyticsConfig, load_analytics
from oura_lab.brief.frame import BriefError

__all__ = [
    "AnalyticsConfig",
    "BriefError",
    "generate_brief",
    "load_analytics",
]
