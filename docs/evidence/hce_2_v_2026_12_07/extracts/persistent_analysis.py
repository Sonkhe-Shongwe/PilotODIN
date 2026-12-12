"""Explicit deterministic mode for the existing owned investigation journal.

Trusted backend composition only. No new public tool, model, worker, table or
schema migration. One DATA lease per advance, one atomic evidence/step commit.
"""
from dataclasses import asdict
import hashlib
import json
import time

try:
    from . import autonomous_analysis as aa, verified_answers
except ImportError:
    import autonomous_analysis as aa, verified_answers

PREFIX = 'Deterministic: '
TOOL = 'verified_analysis'
TOOL_VERSION = 'verified-analysis.v1'
EXPANDED_TOOL_VERSION = 'verified-analysis.v2'
MAX_PLAN_BYTES = 16384
MAX_SECONDS = 60


def requested(objective):
    return isinstance(objective, str) and objective.startswith(PREFIX)


