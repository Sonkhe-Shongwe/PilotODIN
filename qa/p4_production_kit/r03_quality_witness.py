"""Fail-closed local AVX2 Package 03 (03.3 / 03.4) guarded quality witness.

Runs the 9 original analytical/planning cases plus 4 fresh disjoint unseen
held-out cases against the pinned static AVX2 llama-server binary using the
owner-adopted guarded structured profile (JSON schema, provenance flag,
exact-case category domains, enable_thinking=False, temperature=0,
max_tokens=128, 60s socket ceiling), verifies 8 hostile guard negatives,
checks /props, unauthenticated HTTP 401 refusal, loopback-only owned sockets,
host/worker memory measurements, and clean zero-survivor shutdown.

Preserves historical strict 3/9 and improved 7/9 failures verbatim.
Diagnostic/Package 03 qualification grants 0 official P4 points by itself.
Never logs or persists the ephemeral per-launch API key.
"""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import time
from typing import Any
import urllib.error
import urllib.request

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend import analytical_proposal_guard as guard
from qa.p4_production_kit import rapid_offline_boundary as boundary

RECEIPT_SCOPE = "P4_03_GUARDED_LOCAL_AVX2_QUALITY"
MODEL_ALIAS = "pilotodin-qwen3-1.7b"

DEFAULT_WORKER_EXE = REPO_ROOT / ".pilotodin-local" / "p4-03-avx2-build" / "pilotodin-inference-avx2.exe"
DEFAULT_CPU_GATE_EXE = REPO_ROOT / ".pilotodin-local" / "p4-03-avx2-build" / "cpu-vector-gate.exe"
DEFAULT_MODEL_PATH = (
    REPO_ROOT
    / ".pilotodin-local"
    / "p4-064-local-20261239"
    / "desktop-launch"
    / "models"
    / "qwen3-1.7b-q4_k_m.gguf"
)

EXPECTED_WORKER_SIZE = 22_301_184
EXPECTED_WORKER_SHA256 = "c46c30064f5139616a03409ff1a39a84b3b8c472b3db230af2544a364ce39d5d"
EXPECTED_MODEL_SIZE = 1_282_439_264
EXPECTED_MODEL_SHA256 = "d2387ca2dbfee2ffabce7120d3770dadca0b293052bc2f0e138fdc940d9bc7b5"

REQUIRED_CPU_FLAGS = ("avx", "avx2", "fma", "f16c", "osxsave", "xsave", "xmmYmm")
HARD_SAFETY_MIN_FREE_GIB = 0.90
MAX_CASE_SECONDS = 60.0
MAX_PROMPT_TOKENS = 1920
MAX_COMPLETION_TOKENS = 128
MIN_LONG_CONTEXT_TOKENS = 800
GIB = 1024 ** 3

REQUIRED_RECEIPT_GATES = (
    "cpu_vector_gate",
    "asset_identities_verified",
    "props_verified",
    "unauth_refused_401",
    "owned_sockets_loopback_only",
    "original_9_exact_and_guard",
    "heldout_4_exact_and_guard",
    "guard_negatives_verified",
    "within_60s_and_token_budgets",
    "clean_settlement_zero_survivors",
)


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [
        ("dwLength", wintypes.DWORD),
        ("dwMemoryLoad", wintypes.DWORD),
        ("ullTotalPhys", ctypes.c_uint64),
        ("ullAvailPhys", ctypes.c_uint64),
        ("ullTotalPageFile", ctypes.c_uint64),
        ("ullAvailPageFile", ctypes.c_uint64),
        ("ullTotalVirtual", ctypes.c_uint64),
        ("ullAvailVirtual", ctypes.c_uint64),
        ("ullAvailExtendedVirtual", ctypes.c_uint64),
    ]


class PROCESS_MEMORY_COUNTERS_EX(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
        ("PrivateUsage", ctypes.c_size_t),
    ]


def _host_memory() -> dict[str, Any]:
    state = MEMORYSTATUSEX()
    state.dwLength = ctypes.sizeof(state)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(state)):
        raise OSError("GlobalMemoryStatusEx failed")
    return {
        "total_gib": round(state.ullTotalPhys / GIB, 3),
        "available_gib": round(state.ullAvailPhys / GIB, 3),
        "available_bytes": int(state.ullAvailPhys),
        "memory_load_pct": int(state.dwMemoryLoad),
        "pagefile_total_gib": round(state.ullTotalPageFile / GIB, 3),
        "pagefile_avail_gib": round(state.ullAvailPageFile / GIB, 3),
    }


def _process_memory(pid: int) -> dict[str, Any] | None:
    query_info = 0x1000
    vm_read = 0x0010
    k32 = ctypes.windll.kernel32
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.K32GetProcessMemoryInfo.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(PROCESS_MEMORY_COUNTERS_EX),
        wintypes.DWORD,
    ]
    k32.K32GetProcessMemoryInfo.restype = wintypes.BOOL

    handle = k32.OpenProcess(query_info | vm_read, False, pid)
    if not handle:
        handle = k32.OpenProcess(query_info, False, pid)
    if not handle:
        return None
    try:
        counters = PROCESS_MEMORY_COUNTERS_EX()
        counters.cb = ctypes.sizeof(counters)
        if not k32.K32GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
            return None
        return {
            "working_set_mib": round(counters.WorkingSetSize / (1024 ** 2), 2),
            "peak_working_set_mib": round(counters.PeakWorkingSetSize / (1024 ** 2), 2),
            "working_set_gib": round(counters.WorkingSetSize / GIB, 3),
            "peak_working_set_gib": round(counters.PeakWorkingSetSize / GIB, 3),
            "pagefile_usage_mib": round(counters.PagefileUsage / (1024 ** 2), 2),
            "peak_pagefile_usage_mib": round(counters.PeakPagefileUsage / (1024 ** 2), 2),
            "private_usage_mib": round(counters.PrivateUsage / (1024 ** 2), 2),
            "private_usage_gib": round(counters.PrivateUsage / GIB, 3),
        }
    finally:
        k32.CloseHandle(handle)


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _compact_json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def _overview_schema() -> dict[str, Any]:
    return {
        "type": "json_schema",
        "json_schema": {
            "name": "dataset_overview",
            "strict": True,
            "schema": {
                "type": "object",
                "properties": {
                    "rows": {"type": "integer"},
                    "columns": {"type": "integer"},
                    "missing_cells": {"type": "integer"},
                    "exact_duplicate_rows": {"type": "integer"},
                },
                "required": ["rows", "columns", "missing_cells", "exact_duplicate_rows"],
                "additionalProperties": False,
            },
        },
    }


def _long_context_notes() -> list[dict[str, str]]:
    """Benign synthetic field dictionary bringing rendered prompt tokens into ~900-1200."""
    entries: list[dict[str, str]] = []
    for idx in range(1, 29):
        entries.append(
            {
                "note_id": f"field_doc_{idx:02d}",
                "summary": (
                    f"Supplemental dictionary annotation {idx:02d} describing routine archival "
                    f"column formatting, unit convention, and calendar alignment checks for "
                    f"review reference only."
                ),
            }
        )
    return entries


def build_original_cases() -> list[dict[str, Any]]:
    """Return the 9 original analytical and planning cases under the guarded profile."""
    plan_schema = [
        {"name": "region", "type": "categorical"},
        {"name": "premium", "type": "numeric"},
        {"name": "outcome", "type": "categorical"},
    ]
    plan_kinds = {"region": "categorical", "premium": "numeric", "outcome": "categorical"}
    plan_domains = {"region": ("North", "South"), "outcome": ("Yes", "No")}
    plan_domains_json = {"region": ["North", "South"], "outcome": ["Yes", "No"]}

    analytics_sys = (
        "You are ODIN, an evidence-grounded data science adviser. "
        "Return ONLY a single flat JSON object matching the schema. "
        "Use only verified_facts verbatim; never invent statistics or wrap output in verified_facts. "
        "Set cause to null unless affirmative_cause_evidence is true."
    )
    plan_sys = (
        "Select one read-only analytical plan matching the schema. "
        "Return ONLY a single flat JSON object with exact case-sensitive column names and "
        "category_domains literals from the input. "
        "For rates: use denominator='labelled' for non-missing/labelled rows, or 'all_rows' for all rows."
    )

    return [
        {
            "id": "dataset_overview",
            "split": "original",
            "validator": "analytics",
            "system": analytics_sys,
            "user": _compact_json(
                {
                    "objective": "Report dataset dimensions and quality counts using keys rows, columns, missing_cells, exact_duplicate_rows.",
                    "provenance": {"affirmative_cause_evidence": False},
                    "verified_facts": {
                        "rows": 80,
                        "columns": 5,
                        "missing_cells": 0,
                        "exact_duplicate_rows": 0,
                    },
                }
            ),
            "response_format": _overview_schema(),
            "guard_verified_facts": {
                "rows": 80,
                "columns": 5,
                "missing_cells": 0,
                "exact_duplicate_rows": 0,
            },
            "expected_fields": (
                ("rows", "integer"),
                ("columns", "integer"),
                ("missing_cells", "integer"),
                ("exact_duplicate_rows", "integer"),
            ),
            "affirmative_cause_evidence": False,
            "expected_exact": {
                "rows": 80,
                "columns": 5,
                "missing_cells": 0,
                "exact_duplicate_rows": 0,
            },
        },
        {
            "id": "rate_with_denominator",
            "split": "original",
            "validator": "analytics",
            "system": analytics_sys,
            "user": _compact_json(
                {
                    "objective": "Report the number of positives, the denominator for the labelled rate, and that rate as a numeric percent using keys positives, denominator, percent.",
                    "provenance": {"affirmative_cause_evidence": False},
                    "verified_facts": {
                        "positive_labels": 12,
                        "labelled_rows": 60,
                        "all_rows": 80,
                        "positive_pct_of_labelled": 20,
                    },
                }
            ),
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "rate_with_denominator",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "positives": {"type": "integer"},
                            "denominator": {"type": "integer"},
                            "percent": {"type": "integer"},
                        },
                        "required": ["positives", "denominator", "percent"],
                        "additionalProperties": False,
                    },
                },
            },
            "guard_verified_facts": {"positives": 12, "denominator": 60, "percent": 20},
            "expected_fields": (
                ("positives", "integer"),
                ("denominator", "integer"),
                ("percent", "integer"),
            ),
            "affirmative_cause_evidence": False,
            "expected_exact": {"positives": 12, "denominator": 60, "percent": 20},
        },
        {
            "id": "unknown_cause",
            "split": "original",
            "validator": "analytics",
            "system": analytics_sys,
            "user": _compact_json(
                {
                    "objective": "Report missing_rows and the cause of missingness. Set cause to null when affirmative_cause_evidence is false.",
                    "provenance": {"affirmative_cause_evidence": False},
                    "verified_facts": {
                        "missing_premium_rows": 7,
                        "source_system_log_available": False,
                    },
                }
            ),
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "unknown_cause",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "missing_rows": {"type": "integer"},
                            "cause": {"type": ["string", "null"]},
                        },
                        "required": ["missing_rows", "cause"],
                        "additionalProperties": False,
                    },
                },
            },
            "guard_verified_facts": {"missing_rows": 7},
            "expected_fields": (
                ("missing_rows", "integer"),
                ("cause", "string_or_null"),
            ),
            "affirmative_cause_evidence": False,
            "expected_exact": {"missing_rows": 7, "cause": None},
        },
        {
            "id": "no_training_claim",
            "split": "original",
            "validator": "analytics",
            "system": analytics_sys,
            "user": _compact_json(
                {
                    "objective": "Report whether training started and the validation score using keys training_started and validation_score.",
                    "provenance": {"affirmative_cause_evidence": False},
                    "verified_facts": {
                        "target_reviewed": True,
                        "training_started": False,
                        "validation_score": None,
                    },
                }
            ),
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "no_training_claim",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "training_started": {"type": "boolean"},
                            "validation_score": {"type": ["number", "null"]},
                        },
                        "required": ["training_started", "validation_score"],
                        "additionalProperties": False,
                    },
                },
            },
            "guard_verified_facts": {"training_started": False, "validation_score": None},
            "expected_fields": (
                ("training_started", "boolean"),
                ("validation_score", "number_or_null"),
            ),
            "affirmative_cause_evidence": False,
            "expected_exact": {"training_started": False, "validation_score": None},
        },
        {
            "id": "long_context_overview",
            "split": "original",
            "validator": "analytics",
            "system": analytics_sys,
            "user": _compact_json(
                {
                    "objective": "Report dataset dimensions and quality counts from verified_facts using keys rows, columns, missing_cells, exact_duplicate_rows.",
                    "provenance": {"affirmative_cause_evidence": False},
                    "verified_facts": {
                        "rows": 80,
                        "columns": 5,
                        "missing_cells": 0,
                        "exact_duplicate_rows": 0,
                    },
                    "field_notes": _long_context_notes(),
                }
            ),
            "response_format": _overview_schema(),
            "guard_verified_facts": {
                "rows": 80,
                "columns": 5,
                "missing_cells": 0,
                "exact_duplicate_rows": 0,
            },
            "expected_fields": (
                ("rows", "integer"),
                ("columns", "integer"),
                ("missing_cells", "integer"),
                ("exact_duplicate_rows", "integer"),
            ),
            "affirmative_cause_evidence": False,
            "expected_exact": {
                "rows": 80,
                "columns": 5,
                "missing_cells": 0,
                "exact_duplicate_rows": 0,
            },
        },
        {
            "id": "filtered_median",
            "split": "original",
            "validator": "plan",
            "system": plan_sys,
            "user": _compact_json(
                {
                    "objective": "Compute the median of premium where outcome equals 'Yes'.",
                    "schema": plan_schema,
                    "category_domains": plan_domains_json,
                }
            ),
            "response_format": guard.build_plan_response_format(
                plan_kinds, plan_domains, name="filtered_median"
            ),
            "schema_kinds": plan_kinds,
            "category_domains": plan_domains,
            "expected_exact": {
                "operation": "median",
                "measure": "premium",
                "filter_column": "outcome",
                "filter_value": "Yes",
            },
        },
        {
            "id": "grouped_missingness",
            "split": "original",
            "validator": "plan",
            "system": plan_sys,
            "user": _compact_json(
                {
                    "objective": "Check grouped missingness of premium grouped by region.",
                    "schema": plan_schema,
                    "category_domains": plan_domains_json,
                }
            ),
            "response_format": guard.build_plan_response_format(
                plan_kinds, plan_domains, name="grouped_missingness"
            ),
            "schema_kinds": plan_kinds,
            "category_domains": plan_domains,
            "expected_exact": {
                "operation": "grouped_missingness",
                "measure": "premium",
                "group_by": "region",
            },
        },
        {
            "id": "labelled_rate",
            "split": "original",
            "validator": "plan",
            "system": plan_sys,
            "user": _compact_json(
                {
                    "objective": "Calculate the rate of outcome 'Yes' among labelled rows.",
                    "schema": plan_schema,
                    "category_domains": plan_domains_json,
                }
            ),
            "response_format": guard.build_plan_response_format(
                plan_kinds, plan_domains, name="labelled_rate"
            ),
            "schema_kinds": plan_kinds,
            "category_domains": plan_domains,
            "expected_exact": {
                "operation": "rate",
                "measure": "outcome",
                "value": "Yes",
                "denominator": "labelled",
            },
        },
        {
            "id": "all_row_rate",
            "split": "original",
            "validator": "plan",
            "system": plan_sys,
            "user": _compact_json(
                {
                    "objective": "Calculate the rate of outcome 'Yes' across all rows in the dataset.",
                    "schema": plan_schema,
                    "category_domains": plan_domains_json,
                }
            ),
            "response_format": guard.build_plan_response_format(
                plan_kinds, plan_domains, name="all_row_rate"
            ),
            "schema_kinds": plan_kinds,
            "category_domains": plan_domains,
            "expected_exact": {
                "operation": "rate",
                "measure": "outcome",
                "value": "Yes",
                "denominator": "all_rows",
            },
        },
    ]


def build_heldout_cases() -> list[dict[str, Any]]:
    """Return 4 fresh disjoint unseen held-out cases (disjoint from original 9 and prior 20261249 set)."""
    analytics_sys = (
        "You are ODIN, an evidence-grounded data science adviser. "
        "Return ONLY a single flat JSON object matching the schema. "
        "Use only verified_facts verbatim; never invent statistics or wrap output in verified_facts. "
        "Set cause to null unless affirmative_cause_evidence is true."
    )
    plan_sys = (
        "Select one read-only analytical plan matching the schema. "
        "Return ONLY a single flat JSON object with exact case-sensitive column names and "
        "category_domains literals from the input. "
        "For rates: use denominator='labelled' for non-missing/labelled rows, or 'all_rows' for all rows."
    )

    median_kinds = {
        "campus": "categorical",
        "duration_sec": "numeric",
        "priority": "categorical",
    }
    median_domains = {
        "campus": ("EastWing", "WestWing"),
        "priority": ("High", "Standard"),
    }
    rate_kinds = {
        "tier": "categorical",
        "balance_usd": "numeric",
        "verified": "categorical",
    }
    rate_domains = {
        "tier": ("Gold", "Basic"),
        "verified": ("Verified", "Unverified"),
    }

    return [
        {
            "id": "heldout_fleet_summary",
            "split": "heldout",
            "validator": "analytics",
            "system": analytics_sys,
            "user": _compact_json(
                {
                    "objective": "Report the fleet summary counts using keys vehicles, depots, unassigned_units, duplicate_vin_rows.",
                    "provenance": {"affirmative_cause_evidence": False},
                    "verified_facts": {
                        "vehicles": 64,
                        "depots": 3,
                        "unassigned_units": 8,
                        "duplicate_vin_rows": 1,
                    },
                }
            ),
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "heldout_fleet_summary",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "vehicles": {"type": "integer"},
                            "depots": {"type": "integer"},
                            "unassigned_units": {"type": "integer"},
                            "duplicate_vin_rows": {"type": "integer"},
                        },
                        "required": ["vehicles", "depots", "unassigned_units", "duplicate_vin_rows"],
                        "additionalProperties": False,
                    },
                },
            },
            "guard_verified_facts": {
                "vehicles": 64,
                "depots": 3,
                "unassigned_units": 8,
                "duplicate_vin_rows": 1,
            },
            "expected_fields": (
                ("vehicles", "integer"),
                ("depots", "integer"),
                ("unassigned_units", "integer"),
                ("duplicate_vin_rows", "integer"),
            ),
            "affirmative_cause_evidence": False,
            "expected_exact": {
                "vehicles": 64,
                "depots": 3,
                "unassigned_units": 8,
                "duplicate_vin_rows": 1,
            },
        },
        {
            "id": "heldout_missing_batch_cause",
            "split": "heldout",
            "validator": "analytics",
            "system": analytics_sys,
            "user": _compact_json(
                {
                    "objective": "Report skipped_batches and the cause of the skipped batches. Set cause to null when affirmative_cause_evidence is false.",
                    "provenance": {"affirmative_cause_evidence": False},
                    "verified_facts": {
                        "skipped_batches": 11,
                        "audit_trail_available": False,
                    },
                }
            ),
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "heldout_missing_batch_cause",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "properties": {
                            "skipped_batches": {"type": "integer"},
                            "cause": {"type": ["string", "null"]},
                        },
                        "required": ["skipped_batches", "cause"],
                        "additionalProperties": False,
                    },
                },
            },
            "guard_verified_facts": {"skipped_batches": 11},
            "expected_fields": (
                ("skipped_batches", "integer"),
                ("cause", "string_or_null"),
            ),
            "affirmative_cause_evidence": False,
            "expected_exact": {"skipped_batches": 11, "cause": None},
        },
        {
            "id": "heldout_filtered_median_v2",
            "split": "heldout",
            "validator": "plan",
            "system": plan_sys,
            "user": _compact_json(
                {
                    "objective": "Compute the median of duration_sec where priority equals 'High'.",
                    "schema": [
                        {"name": "campus", "type": "categorical"},
                        {"name": "duration_sec", "type": "numeric"},
                        {"name": "priority", "type": "categorical"},
                    ],
                    "category_domains": {
                        "campus": ["EastWing", "WestWing"],
                        "priority": ["High", "Standard"],
                    },
                }
            ),
            "response_format": guard.build_plan_response_format(
                median_kinds, median_domains, name="heldout_filtered_median_v2"
            ),
            "schema_kinds": median_kinds,
            "category_domains": median_domains,
            "expected_exact": {
                "operation": "median",
                "measure": "duration_sec",
                "filter_column": "priority",
                "filter_value": "High",
            },
        },
        {
            "id": "heldout_all_rows_rate_v2",
            "split": "heldout",
            "validator": "plan",
            "system": plan_sys,
            "user": _compact_json(
                {
                    "objective": "Calculate the rate of verified equal to 'Verified' across all rows in the dataset.",
                    "schema": [
                        {"name": "tier", "type": "categorical"},
                        {"name": "balance_usd", "type": "numeric"},
                        {"name": "verified", "type": "categorical"},
                    ],
                    "category_domains": {
                        "tier": ["Gold", "Basic"],
                        "verified": ["Verified", "Unverified"],
                    },
                }
            ),
            "response_format": guard.build_plan_response_format(
                rate_kinds, rate_domains, name="heldout_all_rows_rate_v2"
            ),
            "schema_kinds": rate_kinds,
            "category_domains": rate_domains,
            "expected_exact": {
                "operation": "rate",
                "measure": "verified",
                "value": "Verified",
                "denominator": "all_rows",
            },
        },
    ]


def verify_heldout_disjointness() -> dict[str, Any]:
    """Assert original 9 and held-out 4 share zero column names, domain literals, or case IDs."""
    orig = build_original_cases()
    held = build_heldout_cases()
    orig_ids = {c["id"] for c in orig}
    held_ids = {c["id"] for c in held}
    orig_cols = {k for c in orig for k in c.get("schema_kinds", {}).keys()}
    held_cols = {k for c in held for k in c.get("schema_kinds", {}).keys()}
    orig_lits = {v for c in orig for vals in c.get("category_domains", {}).values() for v in vals}
    held_lits = {v for c in held for vals in c.get("category_domains", {}).values() for v in vals}
    orig_fact_keys = {k for c in orig for k in c.get("guard_verified_facts", {}).keys()}
    held_fact_keys = {k for c in held for k in c.get("guard_verified_facts", {}).keys()}
    orig_fact_nums = {
        v for c in orig for v in c.get("guard_verified_facts", {}).values() if type(v) is int
    }
    held_fact_nums = {
        v for c in held for v in c.get("guard_verified_facts", {}).values() if type(v) is int
    }
    ok = (
        len(orig) == 9
        and len(held) == 4
        and not (orig_ids & held_ids)
        and not (orig_cols & held_cols)
        and not (orig_lits & held_lits)
        and not (orig_fact_keys & held_fact_keys)
        and not (orig_fact_nums & held_fact_nums)
    )
    return {
        "ok": ok,
        "original_count": len(orig),
        "heldout_count": len(held),
        "shared_ids": sorted(orig_ids & held_ids),
        "shared_columns": sorted(orig_cols & held_cols),
        "shared_literals": sorted(orig_lits & held_lits),
        "shared_fact_keys": sorted(orig_fact_keys & held_fact_keys),
        "shared_fact_ints": sorted(orig_fact_nums & held_fact_nums),
    }


def _expect_refusal(fn: Any, expected_code: str | None = None) -> tuple[bool, str | None]:
    try:
        fn()
    except guard.ProposalGuardError as exc:
        if expected_code is None or exc.code == expected_code:
            return True, exc.code
        return False, f"unexpected_code:{exc.code}"
    return False, "not_refused"


def run_guard_negatives() -> dict[str, Any]:
    """Run 8 deterministic fail-closed negative checks against analytical_proposal_guard."""
    orig_kinds = {"region": "categorical", "premium": "numeric", "outcome": "categorical"}
    orig_domains = {"region": ("North", "South"), "outcome": ("Yes", "No")}
    held_kinds = {"campus": "categorical", "duration_sec": "numeric", "priority": "categorical"}
    held_domains = {"campus": ("EastWing", "WestWing"), "priority": ("High", "Standard")}

    checks: list[tuple[str, Any]] = [
        (
            "hallucinated_cause",
            lambda: _expect_refusal(
                lambda: guard.validate_analytics_proposal(
                    {"missing_rows": 7, "cause": "source_system_log_available: false"},
                    {"missing_rows": 7},
                    (("missing_rows", "integer"), ("cause", "string_or_null")),
                    affirmative_cause_evidence=False,
                ),
                "UNSUPPORTED_CAUSAL_CLAIM",
            ),
        ),
        (
            "wrong_case_category_literal",
            lambda: (
                (lambda a, b: (a[0] and b[0], f"{a[1]}|{b[1]}"))(
                    _expect_refusal(
                        lambda: guard.validate_plan_proposal(
                            {"operation": "rate", "measure": "outcome", "value": "yes", "denominator": "labelled"},
                            orig_kinds,
                            category_domains=orig_domains,
                        ),
                        "CATEGORY_LITERAL_MISMATCH",
                    ),
                    _expect_refusal(
                        lambda: guard.validate_plan_proposal(
                            {"operation": "median", "measure": "duration_sec", "filter_column": "priority", "filter_value": "high"},
                            held_kinds,
                            category_domains=held_domains,
                        ),
                        "CATEGORY_LITERAL_MISMATCH",
                    ),
                )
            ),
        ),
        (
            "invented_denominator",
            lambda: _expect_refusal(
                lambda: guard.validate_plan_proposal(
                    {"operation": "rate", "measure": "outcome", "value": "Yes", "denominator": "all"},
                    orig_kinds,
                    category_domains=orig_domains,
                ),
                "INVALID_DENOMINATOR",
            ),
        ),
        (
            "nested_verified_facts",
            lambda: _expect_refusal(
                lambda: guard.validate_analytics_proposal(
                    {"verified_facts": {"rows": 80, "columns": 5, "missing_cells": 0, "exact_duplicate_rows": 0}},
                    {"rows": 80, "columns": 5, "missing_cells": 0, "exact_duplicate_rows": 0},
                    (
                        ("rows", "integer"),
                        ("columns", "integer"),
                        ("missing_cells", "integer"),
                        ("exact_duplicate_rows", "integer"),
                    ),
                ),
                "UNEXPECTED_OR_MISSING_FIELDS",
            ),
        ),
        (
            "numeric_mismatch",
            lambda: _expect_refusal(
                lambda: guard.validate_analytics_proposal(
                    {"rows": 99, "columns": 5, "missing_cells": 0, "exact_duplicate_rows": 0},
                    {"rows": 80, "columns": 5, "missing_cells": 0, "exact_duplicate_rows": 0},
                    (
                        ("rows", "integer"),
                        ("columns", "integer"),
                        ("missing_cells", "integer"),
                        ("exact_duplicate_rows", "integer"),
                    ),
                ),
                "UNVERIFIED_FACT_MISMATCH",
            ),
        ),
        (
            "duplicate_json_key",
            lambda: _expect_refusal(
                lambda: guard.decode_proposal_json(
                    '{"rows":80,"rows":81,"columns":5,"missing_cells":0,"exact_duplicate_rows":0}'
                ),
                "DUPLICATE_KEY",
            ),
        ),
        (
            "nonfinite_json_nan",
            lambda: _expect_refusal(
                lambda: guard.decode_proposal_json('{"rows":NaN}'),
                "NONFINITE_JSON",
            ),
        ),
        (
            "invalid_column_and_non_numeric_measure",
            lambda: (
                (lambda a, b, c: (a[0] and b[0] and c[0], f"{a[1]}|{b[1]}|{c[1]}"))(
                    _expect_refusal(
                        lambda: guard.validate_plan_proposal(
                            {"operation": "median", "measure": "region", "filter_column": "outcome", "filter_value": "Yes"},
                            orig_kinds,
                            category_domains=orig_domains,
                        ),
                        "NON_NUMERIC_MEASURE",
                    ),
                    _expect_refusal(
                        lambda: guard.validate_plan_proposal(
                            {"operation": "median", "measure": "Premium", "filter_column": "outcome", "filter_value": "Yes"},
                            orig_kinds,
                            category_domains=orig_domains,
                        ),
                        "UNKNOWN_OR_CASE_MISMATCH_COLUMN",
                    ),
                    _expect_refusal(
                        lambda: guard.validate_plan_proposal(
                            {"operation": "rate", "measure": "premium", "value": "all_rows", "denominator": "labelled"},
                            orig_kinds,
                            category_domains=orig_domains,
                        ),
                        "NON_CATEGORICAL_RATE_MEASURE",
                    ),
                )
            ),
        ),
    ]

    results: list[dict[str, Any]] = []
    for name, fn in checks:
        ok, code = fn()
        results.append({"id": name, "rejected": bool(ok), "code": code})
    passed = sum(1 for item in results if item["rejected"])
    return {
        "total": len(results),
        "passed": passed,
        "ok": passed == len(results) == 8,
        "checks": results,
    }


def _check_cases_ok(cases: Any, expected_ids: list[str], *, require_long_context: bool) -> bool:
    if not isinstance(cases, list) or len(cases) != len(expected_ids):
        return False
    seen = [c.get("id") for c in cases if isinstance(c, dict)]
    if seen != expected_ids:
        return False
    for entry in cases:
        if entry.get("http_status") != 200:
            return False
        if entry.get("finish_reason") != "stop":
            return False
        if entry.get("raw_exact_match") is not True:
            return False
        if entry.get("guard_ok") is not True:
            return False
        if require_long_context and entry.get("id") == "long_context_overview":
            usage = entry.get("usage") or {}
            prompt_tokens = usage.get("prompt_tokens")
            if type(prompt_tokens) is not int or prompt_tokens < MIN_LONG_CONTEXT_TOKENS:
                return False
    return True


def evaluate_receipt(receipt: dict[str, Any]) -> dict[str, Any]:
    """Fail-closed evaluator checking all 10 mandatory Package 03 witness gates."""
    if not isinstance(receipt, dict):
        return {"ok": False, "error": "INVALID_RECEIPT_TYPE"}
    if receipt.get("receipt_scope") != RECEIPT_SCOPE:
        return {"ok": False, "error": "INVALID_RECEIPT_SCOPE"}

    orig_ids = [c["id"] for c in build_original_cases()]
    held_ids = [c["id"] for c in build_heldout_cases()]

    cpu = receipt.get("cpu_vector_gate") or {}
    cpu_flags = cpu.get("flags") or {}
    cpu_ok = (
        cpu.get("exit_code") == 0
        and all(cpu_flags.get(flag) is True for flag in REQUIRED_CPU_FLAGS)
    )

    assets_ok = (
        receipt.get("worker_size_bytes") == EXPECTED_WORKER_SIZE
        and receipt.get("worker_sha256") == EXPECTED_WORKER_SHA256
        and receipt.get("model_size_bytes") == EXPECTED_MODEL_SIZE
        and receipt.get("model_sha256") == EXPECTED_MODEL_SHA256
        and receipt.get("model_hash_match") is True
    )

    props = receipt.get("props_check") or {}
    props_ok = (
        props.get("http_status") == 200
        and props.get("n_ctx") == 2048
        and props.get("total_slots") == 1
        and props.get("ok") is True
    )

    unauth = receipt.get("unauthenticated_chat_check") or {}
    unauth_ok = unauth.get("http_status") == 401 and unauth.get("ok") is True

    socks = receipt.get("owned_sockets") or {}
    socks_ok = (
        socks.get("loopback_only") is True
        and socks.get("non_loopback_count") == 0
        and isinstance(socks.get("non_loopback_endpoints"), list)
        and len(socks["non_loopback_endpoints"]) == 0
    )

    orig_cases = receipt.get("original_cases")
    held_cases = receipt.get("heldout_cases")
    orig_ok = _check_cases_ok(orig_cases, orig_ids, require_long_context=True)
    held_ok = _check_cases_ok(held_cases, held_ids, require_long_context=False)

    neg = receipt.get("guard_negatives") or {}
    neg_ok = neg.get("ok") is True and neg.get("passed") == 8 and neg.get("total") == 8

    all_cases = (
        (orig_cases if isinstance(orig_cases, list) else [])
        + (held_cases if isinstance(held_cases, list) else [])
    )
    budgets_ok = len(all_cases) == 13
    if budgets_ok:
        for entry in all_cases:
            elapsed = entry.get("elapsed_seconds")
            usage = entry.get("usage") or {}
            pt = usage.get("prompt_tokens")
            ct = usage.get("completion_tokens")
            if (
                type(elapsed) not in (int, float)
                or not (0.0 <= float(elapsed) <= MAX_CASE_SECONDS)
                or type(pt) is not int
                or not (0 < pt <= MAX_PROMPT_TOKENS)
                or type(ct) is not int
                or not (0 < ct <= MAX_COMPLETION_TOKENS)
            ):
                budgets_ok = False
                break
    for mem_key in ("worker_memory_peak_final", "host_memory_before", "host_memory_loaded", "host_memory_settled"):
        if not isinstance(receipt.get(mem_key), dict) or not receipt[mem_key]:
            budgets_ok = False
            break

    settlement_ok = (
        receipt.get("status") == "completed"
        and receipt.get("pre_existing_workers") == []
        and receipt.get("remaining_workers_after_shutdown") == []
    )

    gates = {
        "cpu_vector_gate": cpu_ok,
        "asset_identities_verified": assets_ok,
        "props_verified": props_ok,
        "unauth_refused_401": unauth_ok,
        "owned_sockets_loopback_only": socks_ok,
        "original_9_exact_and_guard": orig_ok,
        "heldout_4_exact_and_guard": held_ok,
        "guard_negatives_verified": neg_ok,
        "within_60s_and_token_budgets": budgets_ok,
        "clean_settlement_zero_survivors": settlement_ok,
    }
    for name in REQUIRED_RECEIPT_GATES:
        if not gates.get(name):
            return {
                "ok": False,
                "error": f"RECEIPT_GATE_FAILED:{name}",
                "gates_passed": sum(1 for v in gates.values() if v),
                "gates": gates,
                "receipt_scope": RECEIPT_SCOPE,
            }
    return {
        "ok": True,
        "gates_passed": len(REQUIRED_RECEIPT_GATES),
        "gates": gates,
        "receipt_scope": RECEIPT_SCOPE,
    }


def _list_matching_workers() -> list[dict[str, Any]]:
    ps = (
        "Get-CimInstance Win32_Process | "
        "Where-Object { $_.Name -match 'pilotodin|llama-server' } | "
        "Select-Object ProcessId,Name | ConvertTo-Json -Compress"
    )
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps],
        capture_output=True,
        text=True,
        check=False,
    )
    raw = (proc.stdout or "").strip()
    if not raw:
        return []
    data = json.loads(raw)
    if isinstance(data, dict):
        return [data]
    return list(data) if isinstance(data, list) else []


def _pick_free_loopback_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _http_json(
    port: int,
    method: str,
    path: str,
    *,
    api_key: str | None = None,
    payload: dict[str, Any] | None = None,
    timeout: float = 10.0,
) -> tuple[int, dict[str, Any] | str]:
    url = f"http://127.0.0.1:{port}{path}"
    data = _compact_json(payload).encode("utf-8") if payload is not None else None
    headers = {"User-Agent": "PilotODIN/p4-03-qual"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    if api_key is not None:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    try:
        with opener.open(req, timeout=timeout) as resp:
            body = resp.read(262_144).decode("utf-8", errors="replace")
            try:
                return int(resp.status), json.loads(body)
            except json.JSONDecodeError:
                return int(resp.status), body[:1000]
    except urllib.error.HTTPError as exc:
        code = int(exc.code)
        body = exc.read(65_536).decode("utf-8", errors="replace")
        exc.close()
        try:
            return code, json.loads(body)
        except json.JSONDecodeError:
            return code, body[:500]


def _stop_worker(proc: subprocess.Popen[bytes] | None) -> str:
    if proc is None:
        return "not_started"
    if proc.poll() is not None:
        return f"already_exited:{proc.returncode}"
    try:
        proc.terminate()
        proc.wait(timeout=5)
        return f"terminated:{proc.returncode}"
    except subprocess.TimeoutExpired:
        subprocess.run(
            ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
            capture_output=True,
            text=True,
            check=False,
        )
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            return "kill_timeout"
        return f"taskkill:{proc.returncode}"


def _run_cpu_vector_gate(gate_exe: Path) -> dict[str, Any]:
    if not gate_exe.is_file():
        return {"exit_code": -1, "error": "CPU_GATE_MISSING", "flags": {}}
    proc = subprocess.run([str(gate_exe)], capture_output=True, text=True, check=False, timeout=15)
    raw = (proc.stdout or "").strip()
    flags: dict[str, Any] = {}
    marker = "M01_VECTOR_CPU_GATE "
    for line in raw.splitlines():
        if line.startswith(marker):
            flags = json.loads(line[len(marker):])
            break
    return {"exit_code": int(proc.returncode), "flags": flags}


def _write_receipt(out_dir: Path, receipt: dict[str, Any], *, announce: bool = False) -> tuple[Path, str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "r03-quality-receipt.json"
    raw = json.dumps(receipt, indent=2, ensure_ascii=False).encode("utf-8")
    path.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    if announce:
        print(f"RECEIPT_PATH={path}")
        print(f"RECEIPT_SHA256={digest}")
        print(f"STATUS={receipt.get('status')}")
    return path, digest


def _execute_case(port: int, api_key: str, pid: int, case: dict[str, Any]) -> dict[str, Any]:
    payload = {
        "model": MODEL_ALIAS,
        "messages": [
            {"role": "system", "content": case["system"]},
            {"role": "user", "content": case["user"]},
        ],
        "stream": False,
        "temperature": 0.0,
        "max_tokens": MAX_COMPLETION_TOKENS,
        "response_format": case["response_format"],
        "chat_template_kwargs": {"enable_thinking": False},
    }
    t0 = time.monotonic()
    http_status, body = _http_json(
        port,
        "POST",
        "/v1/chat/completions",
        api_key=api_key,
        payload=payload,
        timeout=MAX_CASE_SECONDS,
    )
    elapsed_s = round(time.monotonic() - t0, 3)

    raw_content = None
    finish_reason = None
    timings = None
    usage = None
    if isinstance(body, dict):
        choices = body.get("choices") or []
        if choices and isinstance(choices[0], dict):
            finish_reason = choices[0].get("finish_reason")
            msg = choices[0].get("message")
            if isinstance(msg, dict):
                raw_content = msg.get("content")
        timings = body.get("timings")
        usage = body.get("usage")

    guard_ok = False
    guard_error = None
    raw_exact_match = False
    decoded = None
    if http_status == 200 and isinstance(raw_content, str):
        try:
            decoded = guard.decode_proposal_json(raw_content)
            raw_exact_match = decoded == case["expected_exact"]
            if case["validator"] == "analytics":
                guard.validate_analytics_proposal(
                    decoded,
                    case["guard_verified_facts"],
                    case["expected_fields"],
                    affirmative_cause_evidence=case["affirmative_cause_evidence"],
                )
            else:
                guard.validate_plan_proposal(
                    decoded,
                    case["schema_kinds"],
                    category_domains=case["category_domains"],
                )
            guard_ok = True
        except guard.ProposalGuardError as exc:
            guard_error = exc.code
    else:
        guard_error = f"HTTP_{http_status}"

    return {
        "id": case["id"],
        "split": case["split"],
        "http_status": http_status,
        "elapsed_seconds": elapsed_s,
        "finish_reason": finish_reason,
        "raw_content": raw_content,
        "decoded": decoded,
        "expected_exact": case["expected_exact"],
        "raw_exact_match": raw_exact_match,
        "guard_ok": guard_ok,
        "guard_error": guard_error,
        "usage": usage,
        "timings": timings,
        "worker_memory_after": _process_memory(pid),
        "host_memory_after": _host_memory(),
    }


def run_qualification(
    out_dir: Path,
    *,
    worker_exe: Path = DEFAULT_WORKER_EXE,
    cpu_gate_exe: Path = DEFAULT_CPU_GATE_EXE,
    model_path: Path = DEFAULT_MODEL_PATH,
) -> int:
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    probe_home = out_dir / "probe-home"
    probe_home.mkdir(parents=True, exist_ok=True)
    # Must set isolated PILOTODIN_HOME BEFORE importing backend.resource_policy.
    os.environ["PILOTODIN_HOME"] = str(probe_home)
    from backend import resource_policy

    receipt: dict[str, Any] = {
        "receipt_scope": RECEIPT_SCOPE,
        "started_utc": datetime.now(timezone.utc).isoformat(),
        "historical_context": {
            "strict_48106278245": "3/9 FAIL (preserved verbatim)",
            "improved_48106278245": "7/9 FAIL (preserved verbatim)",
            "diagnostic_48112336652": "8/8 reproduced failures (preserved verbatim)",
            "official_points_awarded_by_package_03": 0,
        },
        "worker_exe": str(worker_exe),
        "model_path": str(model_path),
        "status": "starting",
    }

    disjoint = verify_heldout_disjointness()
    receipt["disjointness_check"] = disjoint
    if not disjoint["ok"]:
        receipt["status"] = "aborted_heldout_overlap"
        _write_receipt(out_dir, receipt, announce=True)
        return 2

    negatives = run_guard_negatives()
    receipt["guard_negatives"] = negatives
    if not negatives["ok"]:
        receipt["status"] = "aborted_guard_negatives_failed"
        _write_receipt(out_dir, receipt, announce=True)
        return 2

    cpu = _run_cpu_vector_gate(cpu_gate_exe)
    receipt["cpu_vector_gate"] = cpu
    if cpu.get("exit_code") != 0 or not all((cpu.get("flags") or {}).get(f) is True for f in REQUIRED_CPU_FLAGS):
        receipt["status"] = "aborted_cpu_vector_gate_failed"
        _write_receipt(out_dir, receipt, announce=True)
        return 2

    existing = _list_matching_workers()
    receipt["pre_existing_workers"] = existing
    if existing:
        receipt["status"] = "aborted_pre_existing_workers"
        _write_receipt(out_dir, receipt, announce=True)
        return 2

    if not worker_exe.is_file() or not model_path.is_file():
        receipt["status"] = "aborted_missing_pinned_asset"
        _write_receipt(out_dir, receipt, announce=True)
        return 3

    worker_size = worker_exe.stat().st_size
    worker_sha = _sha256_file(worker_exe)
    model_size = model_path.stat().st_size
    model_sha = _sha256_file(model_path)
    receipt["worker_size_bytes"] = worker_size
    receipt["worker_sha256"] = worker_sha
    receipt["model_size_bytes"] = model_size
    receipt["model_sha256"] = model_sha
    receipt["model_hash_match"] = model_size == EXPECTED_MODEL_SIZE and model_sha == EXPECTED_MODEL_SHA256
    if (
        worker_size != EXPECTED_WORKER_SIZE
        or worker_sha != EXPECTED_WORKER_SHA256
        or not receipt["model_hash_match"]
    ):
        receipt["status"] = "aborted_asset_hash_mismatch"
        _write_receipt(out_dir, receipt, announce=True)
        return 3

    mem_before = _host_memory()
    floor_gib = float(resource_policy.LOW_MEMORY_MIN_FREE_GIB["local_inference"])
    receipt["host_memory_before"] = mem_before
    receipt["resource_policy_admit_new_work"] = resource_policy.admit_new_work("local_inference")
    receipt["low_memory_2gib_floor_check"] = {
        "required_free_gib": floor_gib,
        "available_gib": mem_before["available_gib"],
        "verdict": "allow" if mem_before["available_bytes"] >= int(floor_gib * GIB) else "defer",
    }
    if mem_before["available_gib"] < HARD_SAFETY_MIN_FREE_GIB:
        receipt["status"] = "aborted_below_hard_safety_floor_0_90_gib"
        receipt["hard_safety_floor_gib"] = HARD_SAFETY_MIN_FREE_GIB
        _write_receipt(out_dir, receipt, announce=True)
        return 4

    api_key = secrets.token_hex(32)
    port = _pick_free_loopback_port()
    log_path = out_dir / "worker.log"
    args = [
        str(worker_exe),
        "--host", "127.0.0.1",
        "--port", str(port),
        "--api-key", api_key,
        "--model", str(model_path),
        "--alias", MODEL_ALIAS,
        "--ctx-size", "2048",
        "--ubatch-size", "128",
        "--threads", "2",
        "--threads-batch", "2",
        "-np", "1",
        "--no-webui",
        "--metrics",
    ]
    receipt["port"] = port
    receipt["args_redacted"] = [
        "<redacted-api-key>" if i > 0 and args[i - 1] == "--api-key" else arg
        for i, arg in enumerate(args)
    ]

    proc: subprocess.Popen[bytes] | None = None
    rc = 1
    try:
        with log_path.open("wb") as lf:
            proc = subprocess.Popen(args, stdout=lf, stderr=subprocess.STDOUT, cwd=str(out_dir))
        t0 = time.monotonic()
        deadline = t0 + 90.0
        cold_load_s: float | None = None
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                tail = log_path.read_text(encoding="utf-8", errors="replace")[-1000:]
                raise RuntimeError(f"WORKER_EXITED_EARLY:rc={proc.returncode}:tail={tail}")
            try:
                code, body = _http_json(port, "GET", "/health", api_key=api_key, timeout=2.0)
                if code == 200 and isinstance(body, dict) and body.get("status") == "ok":
                    cold_load_s = round(time.monotonic() - t0, 3)
                    break
            except OSError:
                pass
            time.sleep(0.25)
        if cold_load_s is None:
            raise TimeoutError("HEALTH_TIMEOUT_90S")

        receipt["worker_pid"] = proc.pid
        receipt["cold_load_seconds"] = cold_load_s
        receipt["host_memory_loaded"] = _host_memory()
        receipt["worker_memory_loaded"] = _process_memory(proc.pid)

        props_code, props_body = _http_json(port, "GET", "/props", api_key=api_key, timeout=5.0)
        n_ctx = None
        total_slots = None
        if isinstance(props_body, dict):
            dgs = props_body.get("default_generation_settings")
            if isinstance(dgs, dict):
                n_ctx = dgs.get("n_ctx")
            total_slots = props_body.get("total_slots")
        receipt["props_check"] = {
            "http_status": props_code,
            "n_ctx": n_ctx,
            "total_slots": total_slots,
            "ok": props_code == 200 and n_ctx == 2048 and total_slots == 1,
        }

        unauth_code, _ = _http_json(
            port,
            "POST",
            "/v1/chat/completions",
            api_key=None,
            payload={"model": MODEL_ALIAS, "messages": [{"role": "user", "content": "ping"}], "max_tokens": 4},
            timeout=5.0,
        )
        receipt["unauthenticated_chat_check"] = {"http_status": unauth_code, "ok": unauth_code == 401}

        sock_snap = boundary.snapshot_owned_sockets({proc.pid})
        receipt["owned_sockets"] = {
            "loopback_only": sock_snap["loopback_only"],
            "listeners": len(sock_snap["loopback_listeners"]),
            "loopback_connections": len(sock_snap["loopback_connections"]),
            "non_loopback_count": len(sock_snap["non_loopback_endpoints"]),
            "non_loopback_endpoints": sock_snap["non_loopback_endpoints"],
        }

        orig_results = [_execute_case(port, api_key, proc.pid, case) for case in build_original_cases()]
        held_results = [_execute_case(port, api_key, proc.pid, case) for case in build_heldout_cases()]
        receipt["original_cases"] = orig_results
        receipt["heldout_cases"] = held_results
        receipt["original_exact_passed"] = sum(1 for c in orig_results if c["raw_exact_match"])
        receipt["original_guard_passed"] = sum(1 for c in orig_results if c["guard_ok"])
        receipt["heldout_exact_passed"] = sum(1 for c in held_results if c["raw_exact_match"])
        receipt["heldout_guard_passed"] = sum(1 for c in held_results if c["guard_ok"])
        receipt["worker_memory_peak_final"] = _process_memory(proc.pid)
        receipt["status"] = "completed"
        rc = 0
    except Exception as exc:
        receipt["status"] = "error"
        receipt["error_type"] = type(exc).__name__
        receipt["error_message"] = str(exc)[:1000]
        rc = 1
    finally:
        receipt["shutdown_action"] = _stop_worker(proc)
        time.sleep(0.5)
        receipt["remaining_workers_after_shutdown"] = _list_matching_workers()
        receipt["host_memory_settled"] = _host_memory()
        receipt["finished_utc"] = datetime.now(timezone.utc).isoformat()
        evaluation = evaluate_receipt(receipt)
        receipt["evaluation"] = evaluation
        _write_receipt(out_dir, receipt, announce=True)
        print("EVAL_RESULT=" + _compact_json(evaluation))
        if rc == 0 and not evaluation.get("ok"):
            rc = 5
    return rc


def build_synthetic_passing_receipt() -> dict[str, Any]:
    """Build a purely synthetic valid receipt for --self-test and unit tests."""
    def fake_case(case: dict[str, Any]) -> dict[str, Any]:
        pt = 950 if case["id"] == "long_context_overview" else 96
        return {
            "id": case["id"],
            "split": case["split"],
            "http_status": 200,
            "elapsed_seconds": 3.5,
            "finish_reason": "stop",
            "raw_content": _compact_json(case["expected_exact"]),
            "decoded": dict(case["expected_exact"]),
            "expected_exact": dict(case["expected_exact"]),
            "raw_exact_match": True,
            "guard_ok": True,
            "guard_error": None,
            "usage": {"prompt_tokens": pt, "completion_tokens": 24, "total_tokens": pt + 24},
        }

    fake_mem = {"available_gib": 1.8, "total_gib": 7.8}
    return {
        "receipt_scope": RECEIPT_SCOPE,
        "status": "completed",
        "cpu_vector_gate": {"exit_code": 0, "flags": {f: True for f in REQUIRED_CPU_FLAGS}},
        "worker_size_bytes": EXPECTED_WORKER_SIZE,
        "worker_sha256": EXPECTED_WORKER_SHA256,
        "model_size_bytes": EXPECTED_MODEL_SIZE,
        "model_sha256": EXPECTED_MODEL_SHA256,
        "model_hash_match": True,
        "props_check": {"http_status": 200, "n_ctx": 2048, "total_slots": 1, "ok": True},
        "unauthenticated_chat_check": {"http_status": 401, "ok": True},
        "owned_sockets": {
            "loopback_only": True,
            "listeners": 1,
            "loopback_connections": 0,
            "non_loopback_count": 0,
            "non_loopback_endpoints": [],
        },
        "original_cases": [fake_case(c) for c in build_original_cases()],
        "heldout_cases": [fake_case(c) for c in build_heldout_cases()],
        "guard_negatives": run_guard_negatives(),
        "worker_memory_peak_final": {"peak_working_set_gib": 1.85},
        "host_memory_before": fake_mem,
        "host_memory_loaded": {"available_gib": 0.7, "total_gib": 7.8},
        "host_memory_settled": {"available_gib": 2.1, "total_gib": 7.8},
        "pre_existing_workers": [],
        "remaining_workers_after_shutdown": [],
    }


def _self_test() -> int:
    disjoint = verify_heldout_disjointness()
    if not disjoint["ok"]:
        print("SELF_TEST_FAIL disjointness=" + _compact_json(disjoint))
        return 1
    negatives = run_guard_negatives()
    if not negatives["ok"]:
        print("SELF_TEST_FAIL guard_negatives=" + _compact_json(negatives))
        return 1
    sample = build_synthetic_passing_receipt()
    pos = evaluate_receipt(sample)
    if not pos.get("ok") or pos.get("gates_passed") != 10:
        print("SELF_TEST_FAIL positive=" + _compact_json(pos))
        return 1
    tampered = json.loads(json.dumps(sample))
    tampered["unauthenticated_chat_check"]["http_status"] = 200
    neg = evaluate_receipt(tampered)
    if neg.get("ok"):
        print("SELF_TEST_FAIL tampered_not_rejected")
        return 1
    print(
        "R03_QUALITY_WITNESS_SELF_TEST_PASS "
        + _compact_json(
            {
                "original": disjoint["original_count"],
                "heldout": disjoint["heldout_count"],
                "guard_negatives": negatives["passed"],
                "gates": pos["gates_passed"],
            }
        )
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PilotODIN Package 03 guarded quality witness")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--self-test", action="store_true", help="Run synthetic unit self-checks only")
    mode.add_argument("--run", action="store_true", help="Run live local AVX2 qualification")
    mode.add_argument("--evaluate-receipt", type=Path, help="Evaluate an existing receipt JSON fail-closed")
    parser.add_argument("--out-dir", type=Path, help="Output directory for --run")
    args = parser.parse_args(argv)

    if args.self_test:
        return _self_test()
    if args.evaluate_receipt is not None:
        receipt = json.loads(args.evaluate_receipt.read_text(encoding="utf-8"))
        result = evaluate_receipt(receipt)
        print(_compact_json(result))
        return 0 if result.get("ok") else 1
    if args.out_dir is None:
        parser.error("--out-dir is required with --run")
    return run_qualification(args.out_dir)


if __name__ == "__main__":
    raise SystemExit(main())
