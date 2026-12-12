"""Validated, version-scoped filters for read-only Explore calculations.

No row contents are returned. Filters act on a temporary working-data snapshot
and never change Quality's approved dataset or ML model inputs.
"""
from __future__ import annotations

import math
import re
from typing import Any

import numpy as np
import pandas as pd

MAX_FILTERS = 4
MAX_CATEGORIES = 24
_IDENTIFIER = re.compile(r"(?:id|key|code|number)$", re.IGNORECASE)


def label_matches(series: pd.Series, value: str, *, exact: bool = True) -> pd.Series:
    labels = series.astype(str)
    if not exact:
        labels, value = labels.str.casefold(), value.casefold()
    return series.notna() & labels.eq(value)


