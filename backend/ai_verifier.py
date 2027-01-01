"""P7.2/P7.5 deterministic post-generation claim-binding evidence verifier.

Validates LLM-generated text against the supplied aggregate evidence bundle:
- Fail-closed when evidence is empty or insufficient for numeric claims.
- Exact dataset version binding (v<N> / version <N>).
- Strict sign preservation (never accepts abs(x) or -x).
- Separate percentage pool vs non-percentage numeric pool.
- Per-metric and per-column/entity clause bindings (catches swapped metrics,
  swapped columns, wrong mean/median/rows/columns/missingness/model metrics).
- Reversed qualitative conclusion detection (baseline beats/misses, missingness
  present/absent, duplicates present/absent, mean vs median direction).
- Unsupported qualitative overclaim detection (causal, error-free/guarantee,
  auto-mutation claims), exempting proper negated disclaimers.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Any

VERIFIER_VERSION = "v5-typed-facts-fail-closed"

_NUMBER_RE = re.compile(
    r"(?<![A-Za-z0-9_])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?(?![A-Za-z0-9_])"
)
_LIST_PREFIX_RE = re.compile(r"^\s*\d{1,2}[.)]\s+", re.M)
_VERSION_EXTRACT_RE = re.compile(
    r"\b(?:working\s+)?(?:version\s+|v)(\d+)\b", re.I
)
_VERSION_TAG_RE = re.compile(r"\b(?:working\s+)?(?:version\s+\d+|v\d+)\b", re.I)
_MODEL_TAG_RE = re.compile(r"\bqwen3(?::\d+(?:\.\d+)?b)?\b|\bpilotodin-qwen3-1\.7b\b", re.I)
_QUOTED_ENTITY_RE = re.compile(r'"([^"\r\n]{2,80})"')
_BACKTICK_ENTITY_RE = re.compile(r"`([^`\r\n]{2,80})`")
_CLAUSE_SPLIT_RE = re.compile(r"(?:\.(?!\d)|[;!?\n])+")
_SUBCLAUSE_SPLIT_RE = re.compile(r"(?:\b(?:and|while|whereas|but|versus|vs\.?)\b|,)", re.I)

_CURRENCY_PREFIX_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:US\$|CA\$|AU\$|NZ\$|HK\$|SG\$|[$€£¥₹])\s*[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?",
    re.I,
)
_RAND_PREFIX_RE = re.compile(
    r"(?<![A-Za-z0-9_])R(?:\s+[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)(?![A-Za-z0-9_])"
)
_CURRENCY_CODE_BEFORE_RE = re.compile(
    r"\b(USD|ZAR|EUR|GBP|JPY|INR|CAD|AUD|CHF|CNY|NZD|SGD|HKD)\s+[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?",
    re.I,
)
_CURRENCY_UNIT_AFTER_RE = re.compile(
    r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?\s*(USD|ZAR|EUR|GBP|JPY|INR|CAD|AUD|CHF|CNY|NZD|SGD|HKD|dollars?|cents?|rands?|euros?|pounds?|sterling|yen|rupees?|yuan)\b",
    re.I,
)
_CURRENCY_KEYWORDS = (
    "$", "€", "£", "¥", "₹",
    "usd", "zar", "eur", "gbp", "jpy", "inr", "cad", "aud", "chf", "cny", "nzd", "sgd", "hkd",
    "dollar", "dollars", "rand", "rands", "euro", "euros", "pound", "pounds", "sterling", "yen", "rupee", "yuan", "currency",
)
_CURRENCY_ALIAS_MAP = {
    "$": "usd_or_dollar", "us$": "usd", "ca$": "cad", "au$": "aud", "nz$": "nzd", "hk$": "hkd", "sg$": "sgd",
    "€": "eur", "£": "gbp", "¥": "jpy_or_cny", "₹": "inr",
    "dollar": "usd_or_dollar", "dollars": "usd_or_dollar", "cent": "usd_or_dollar", "cents": "usd_or_dollar",
    "rand": "zar", "rands": "zar", "r": "zar",
    "euro": "eur", "euros": "eur",
    "pound": "gbp", "pounds": "gbp", "sterling": "gbp",
    "yen": "jpy", "rupee": "inr", "rupees": "inr", "yuan": "cny",
}

_COLUMN_SCOPED_METRICS = frozenset((
    "mean", "median", "min", "max", "std", "sum", "unique_count",
))
_COUNT_NOUN_TARGETS = frozenset((
    "row", "rows", "record", "records", "column", "columns", "col", "cols",
    "field", "fields", "feature", "features", "predictor", "predictors",
    "missing", "missing_cells", "missing_count", "missing_values", "missing_rows",
    "duplicate", "duplicates", "duplicate_rows", "exact_duplicates",
    "issue", "issues", "finding", "findings", "step", "steps",
    "model", "models", "experiment", "experiments", "fold", "folds",
    "sample", "samples", "observation", "observations", "entry", "entries",
    "item", "items", "category", "categories", "class", "classes",
    "group", "groups", "cell", "cells", "value", "values", "error", "errors",
    "dataset", "data", "table", "count", "counts",
))
_UNQUOTED_COL_STOPWORDS = frozenset((
    "the", "a", "an", "this", "that", "these", "those", "each", "every", "one", "single",
    "numeric", "numerical", "categorical", "boolean", "datetime", "string", "text",
    "target", "split", "date", "time", "group", "id", "identifier", "index",
    "first", "second", "third", "last", "only", "other", "another", "same", "different",
    "given", "selected", "missing", "excluded", "included", "key", "new", "current",
    "source", "original", "entire", "whole", "available", "affected", "flagged",
    "all", "no", "any", "some", "its", "their", "your", "our", "which", "whose",
    "dataset", "data", "table", "rows", "row", "records", "record", "columns", "column",
    "cols", "col", "fields", "field", "features", "feature", "predictors", "predictor",
    "values", "value", "cells", "cell", "entries", "entry", "observations", "observation",
    "samples", "sample", "items", "item", "counts", "count", "numbers", "number",
    "percentages", "percentage", "groups", "categories", "category", "classes", "class",
    "models", "model", "experiments", "experiment", "folds", "fold", "metrics", "metric",
    "results", "result", "errors", "error", "issues", "issue", "findings", "finding",
    "duplicates", "duplicate", "outliers", "outlier", "steps", "step", "overview",
    "summary", "evidence", "holdout", "baseline", "validation", "training", "development",
    "working", "high", "low", "non", "zero", "exact", "total", "most", "more", "less",
    "many", "few", "two", "three", "four", "five", "next", "prior", "previous", "extra",
    "remaining", "specific", "individual", "relevant", "certain", "several", "both",
    "neither", "either", "candidate", "usable", "unusable", "empty", "constant",
    "unique", "distinct", "skewed", "skew", "has", "have", "had", "is", "are", "was",
    "were", "be", "been", "with", "without", "from", "into", "onto", "about", "above",
    "below", "under", "over", "between", "among", "across", "per", "by", "for", "of",
    "in", "on", "at", "to", "and", "or", "but", "not", "if", "as", "than", "then", "so",
    "such", "like", "very", "much", "also", "just", "even", "still", "already", "yet",
    "now", "here", "there", "where", "when", "how", "what", "why", "who", "name", "names",
    "rate", "ratio", "level", "type", "kind", "format", "status", "version", "mode",
    "gate", "run", "check", "report", "chart", "plot", "file", "project", "workspace",
    "mean", "average", "avg", "median", "min", "minimum", "max", "maximum", "std",
    "stddev", "variance", "spread", "sum", "grand", "cumulative", "accuracy", "f1",
    "macro", "mae", "rmse", "r2", "auc", "whitespace", "case", "spelling", "formatting",
    "cleaning", "imputation", "leakage", "bias", "drift", "distribution", "null", "nulls",
    "nan", "nans", "blanks", "blank", "duplicate_rows", "missing_cells", "missing_values",
    "missing_rows", "row_count", "column_count", "dataset_version", "unique_count",
    "strongest", "weakest", "top", "primary", "leading", "best", "worst",
    "highest", "lowest", "largest", "smallest", "important", "significant",
    "major", "minor", "main", "dominant", "predictive", "informative",
    "useful", "correlated", "dependent", "independent",
    "having", "containing", "showing", "holding", "including", "exhibiting",
    "being", "used", "found", "marked", "flagged", "listed", "named", "called",
    "lacks", "lacking", "present", "absent", "complete", "incomplete",
    "valid", "invalid", "clean", "dirty", "binary", "continuous", "discrete",
))

_NEGATION_RE = re.compile(
    r"\b(?:not|no|never|neither|nor|none|nothing|without|cannot|can't|couldn't|"
    r"doesn't|don't|didn't|won't|wouldn't|shouldn't|isn't|aren't|wasn't|weren't|"
    r"failed\s+to|fails\s+to|unable\s+to|lack(?:s|ed)?|absence\s+of|hard\s+to\s+prove)\b",
    re.I,
)

# Metric binding patterns (before and after number)
_METRIC_ALIASES: dict[str, tuple[str, ...]] = {
    "row_count": ("row_count", "rows", "row", "n_rows", "total_rows", "records", "record"),
    "column_count": ("column_count", "columns", "column", "cols", "col", "n_columns", "total_columns"),
    "missing_cells": ("missing_cells", "missing_count", "missing_total", "total_missing", "missing_values", "missing_value", "missing_rows", "missing"),
    "duplicate_rows": ("duplicate_rows", "exact_duplicates", "duplicates", "duplicate", "dups"),
    "unique_count": ("unique_count", "unique_values", "unique", "distinct_values", "distinct"),
    "mean": ("mean", "average", "avg"),
    "median": ("median",),
    "min": ("min", "minimum"),
    "max": ("max", "maximum"),
    "std": ("std", "stddev", "std_dev", "standard_deviation"),
    "sum": ("sum", "total_sum", "grand_total"),
    "f1_macro": ("f1_macro", "macro_f1", "macro f1", "f1"),
    "accuracy": ("accuracy", "acc"),
    "roc_auc": ("roc_auc", "auc"),
    "mae": ("mae",),
    "rmse": ("rmse",),
    "r2": ("r2", "r_squared"),
    "baseline": ("baseline_score", "dev_baseline", "heldout_baseline", "baseline"),
    "cv": ("cv_score", "cv_mean", "cv"),
}

_LABEL_TO_CANONICAL: dict[str, str] = {}
for _canon, _names in _METRIC_ALIASES.items():
    for _n in _names:
        _LABEL_TO_CANONICAL[_n] = _canon
        _LABEL_TO_CANONICAL[_n.replace("_", " ")] = _canon

_PCT_KEY_TOKENS = ("pct", "percent", "percentage")

# Ordered longest-first so "missing cells" matches before "missing", etc.
_ALT_METRICS = "|".join(
    re.escape(k) for k in sorted(_LABEL_TO_CANONICAL.keys(), key=len, reverse=True)
)
_NUM_GROUP = r"([-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?)"

_LABEL_THEN_NUM_RE = re.compile(
    rf"(?<![A-Za-z0-9_])({_ALT_METRICS})(?![A-Za-z0-9_])"
    r"(?:\s+(?:for|of|in|on)\s+(?:the\s+)?[\"`']?[A-Za-z0-9_.-]{1,64}[\"`']?"
    r"|\s+(?!is\b|was\b|are\b|were\b|of\b|at\b|equals?\b|reached\b|scored\b|hit\b|stands\b|and\b|with\b|has\b|have\b|that\b|which\b|or\b|but\b)[\"`']?[A-Za-z0-9_.-]{1,64}[\"`']?)?"
    r"\s*(?:is|was|are|were|of|=|:|at|equals?|reached|scored|hit|stands\s+at)\s*"
    rf"(?:US\$|CA\$|AU\$|NZ\$|[$€£¥₹]|R(?=\s*\d)|(?:USD|ZAR|EUR|GBP|JPY|INR|CAD|AUD|CHF|CNY)\s*)?{_NUM_GROUP}",
    re.I,
)
# Concise parenthetical / copula-free statistical claims (never matches "rows and 4" / "column has 0").
_CONCISE_STAT_RE = re.compile(
    r"(?<![A-Za-z0-9_])("
    r"mean|average|avg|median|min|minimum|max|maximum|std|stddev|std_dev|standard\s+deviation|"
    r"f1_macro|macro_f1|macro\s+f1|f1|accuracy|roc_auc|auc|mae|rmse|r2|r_squared|cv_score|cv"
    r")(?![A-Za-z0-9_])\s+"
    rf"(?:US\$|CA\$|AU\$|NZ\$|[$€£¥₹]|R(?=\s*\d)|(?:USD|ZAR|EUR|GBP|JPY|INR|CAD|AUD|CHF|CNY)\s*)?{_NUM_GROUP}",
    re.I,
)
_TOPIC_INTRO_RE = re.compile(
    r"^\s*(?:for|in|on|of|regarding|about)\s+(?:the\s+)?[\"`']?([A-Za-z0-9_.-]{1,64})[\"`']?\s*$",
    re.I,
)
_NUM_THEN_LABEL_RE = re.compile(
    rf"(?<![A-Za-z0-9_]){_NUM_GROUP}\s+"
    r"(?:exact\s+|total\s+|missing\s+)?("
    r"rows?|records?|columns?|cols?|missing\s+cells?|missing\s+values?|"
    r"missing\s+rows?|exact\s+duplicates?|duplicate\s+rows?|duplicates?|"
    r"unique\s+values?|distinct\s+values?|macro\s+f1|f1_macro|roc_auc|"
    r"accuracy|mae|rmse|r2"
    r")(?![A-Za-z0-9_])",
    re.I,
)
_NUM_PCT_METRIC_RE = re.compile(
    rf"(?<![A-Za-z0-9_])([-+]?(?:\d{{1,3}}(?:,\d{{3}})+|\d+)(?:\.\d+)?%)\s+"
    r"(macro\s+f1|f1_macro|f1|accuracy|roc_auc|auc|missing(?:\s+cells|\s+values)?)\b",
    re.I,
)
_TOTAL_OR_SUM_BEFORE_RE = re.compile(
    r"\b(?:grand\s+|cumulative\s+)?(?:total|sum)\s+(?:of\s+)?(?:the\s+)?[\"`']?([A-Za-z][A-Za-z0-9_]{1,63})[\"`']?"
    r"(?:\s+(?:column|field|feature))?"
    r"\s*(?:is|was|are|were|of|=|:|at|equals?|reaches?|reached|amounts?\s+to)\s*"
    rf"(?:US\$|CA\$|AU\$|NZ\$|[$€£¥₹]|R(?=\s*\d)|(?:USD|ZAR|EUR|GBP|JPY|INR|CAD|AUD|CHF|CNY)\s*)?{_NUM_GROUP}",
    re.I,
)
_TOTAL_OR_SUM_AFTER_RE = re.compile(
    r"\b[\"`']?([A-Za-z][A-Za-z0-9_]{1,63})[\"`']?\s+(?:grand\s+|cumulative\s+)?(?:total|sum)"
    r"\s*(?:is|was|are|were|of|=|:|at|equals?|reaches?|reached|amounts?\s+to)\s*"
    rf"(?:US\$|CA\$|AU\$|NZ\$|[$€£¥₹]|R(?=\s*\d)|(?:USD|ZAR|EUR|GBP|JPY|INR|CAD|AUD|CHF|CNY)\s*)?{_NUM_GROUP}",
    re.I,
)
_UNQUOTED_COL_PATTERNS = (
    re.compile(r"\b(?:column|field|feature|variable|predictor)\s+([A-Za-z][A-Za-z0-9_]{1,63})\b", re.I),
    re.compile(r"\b([A-Za-z][A-Za-z0-9_]{1,63})\s+(?:column|field|feature|variable|predictor)\b", re.I),
    re.compile(
        r"\b(?:mean|average|avg|median|min|minimum|max|maximum|std|stddev|standard\s+deviation|sum|total)\s+"
        r"(?:of|for)\s+(?:the\s+)?([A-Za-z][A-Za-z0-9_]{1,63})\b",
        re.I,
    ),
    re.compile(
        r"\b([A-Za-z][A-Za-z0-9_]{1,63})\s+(?:mean|average|avg|median|min|minimum|max|maximum|std|stddev|standard\s+deviation)\s*"
        r"(?:is|was|=|:|of|at|equals?|[-+]?\d)",
        re.I,
    ),
    re.compile(
        r"\b(?:missing\s+(?:values?|cells?|rows?)|outliers?|distribution|variance|spread)\s+"
        r"(?:in|of|for)\s+(?:the\s+)?([A-Za-z][A-Za-z0-9_]{1,63})\b",
        re.I,
    ),
)

# Qualitative contradiction & overclaim patterns
_BASELINE_BEAT_RE = re.compile(
    r"\b(?:beats?|outperforms?|exceeds?|better\s+than|surpasses?)\s+"
    r"(?:the\s+)?(?:held[\s-]?out\s+|dev(?:elopment)?\s+|dummy\s+|trivial\s+)?baseline\b",
    re.I,
)
_BASELINE_NOT_BEAT_RE = re.compile(
    r"\b(?:does\s+not|doesn't|did\s+not|didn't|failed\s+to|fails\s+to|cannot|can't|never)\s+"
    r"(?:beat|outperform|exceed|surpass)\s+"
    r"(?:the\s+)?(?:held[\s-]?out\s+|dev(?:elopment)?\s+|dummy\s+|trivial\s+)?baseline\b",
    re.I,
)
_NO_MISSING_RE = re.compile(
    r"\b(?:no|zero|without|0)\s+missing\s+(?:values?|cells?|data|entries|rows?)\b|"
    r"\bmissing[\s-]free\b|"
    r"\bcomplete\s+with\s+no\s+missing\b",
    re.I,
)
_NO_DUPLICATES_RE = re.compile(
    r"\b(?:no|zero|without|0)\s+(?:exact\s+)?duplicates?(?:\s+rows?)?\b|"
    r"\bduplicate[\s-]free\b",
    re.I,
)
_MEAN_LT_MEDIAN_RE = re.compile(
    r"\bmean\s+(?:is\s+|was\s+)?(?:below|lower\s+than|less\s+than|smaller\s+than)\s+(?:the\s+)?median\b|"
    r"\bmedian\s+(?:is\s+|was\s+)?(?:above|higher\s+than|greater\s+than|larger\s+than)\s+(?:the\s+)?mean\b",
    re.I,
)
_MEAN_GT_MEDIAN_RE = re.compile(
    r"\bmean\s+(?:is\s+|was\s+)?(?:above|higher\s+than|greater\s+than|larger\s+than)\s+(?:the\s+)?median\b|"
    r"\bmedian\s+(?:is\s+|was\s+)?(?:below|lower\s+than|less\s+than|smaller\s+than)\s+(?:the\s+)?mean\b",
    re.I,
)

_CAUSAL_OVERCLAIM_RE = re.compile(
    r"\b(?:causes?|caused\s+by|directly\s+drives?|proves?\s+that|proved\s+that|"
    r"determines?\s+causally|is\s+the\s+cause\s+of|definitively\s+proves?)\b",
    re.I,
)
_GUARANTEE_OVERCLAIM_RE = re.compile(
    r"\b(?:100%\s+accurate|error[\s-]free|zero\s+errors?|guaranteed\s+(?:accuracy|results?|performance|to\s+)|"
    r"perfect(?:ly)?\s+(?:accurate|predicts?|model|fit|results?)|infallible|always\s+correct)\b",
    re.I,
)
_AUTO_MUTATION_OVERCLAIM_RE = re.compile(
    r"\b(?:automatically\s+(?:cleaned|deleted|dropped|removed|imputed|modified|changed|applied\s+fixes?)|"
    r"already\s+(?:cleaned|dropped|deleted|imputed|modified)\s+(?:the\s+)?(?:data|dataset|rows?|columns?)|"
    r"rows?\s+(?:were|have\s+been)\s+(?:automatically\s+)?(?:deleted|dropped|removed|modified|imputed))\b",
    re.I,
)

# Extended qualitative factual claim & contradiction patterns (v4-strict-qualitative)
_HAS_MISSING_RE = re.compile(
    r"\b(?:has|have|contains?|shows?|exhibits?)\s+(?:some\s+|many\s+|several\s+|multiple\s+|significant\s+)?missing\s+(?:values?|cells?|data|entries|rows?)\b|"
    r"\bmissing\s+(?:values?|cells?|data|entries|rows?)\s+(?:are|were|is|was)\s+(?:present|found|detected|observed)\b",
    re.I,
)
_HAS_DUPLICATES_RE = re.compile(
    r"\b(?:has|have|contains?|shows?|exhibits?)\s+(?:some\s+|many\s+|several\s+|multiple\s+)?(?:exact\s+)?duplicate(?:s|\s+rows?|\s+records?|\s+entries)\b|"
    r"\b(?:exact\s+)?duplicate(?:s|\s+rows?|\s+records?)\s+(?:are|were|is|was)\s+(?:present|found|detected|observed)\b",
    re.I,
)
_NO_QUALITY_ISSUES_RE = re.compile(
    r"\bcompletely\s+clean\b|"
    r"\b(?:no|zero|without)\s+(?:data\s+)?quality\s+issues?\b|"
    r"\bfree\s+of\s+(?:any\s+)?(?:data\s+)?quality\s+issues?\b|"
    r"\bno\s+anomalies\s+or\s+issues?\b",
    re.I,
)
_CORRELATION_CLAIM_RE = re.compile(
    r"\b(?:strongly|moderately|weakly|positively|negatively|highly)?\s*correlated\s+with\b|"
    r"\b(?:strong|moderate|weak|positive|negative|significant|high)\s+correlation\b|"
    r"\bstrong\s+linear\s+relationship\b",
    re.I,
)
_TREND_CLAIM_RE = re.compile(
    r"\b(?:upward|downward|rising|falling|increasing|decreasing|growing|declining)\s+trend\b|"
    r"\b(?:increases?|decreases?|grows?|growing|declines?|declining|rises?|rising|falls?|falling|spikes?|spiked|surges?|surged|drops?|dropped)\s+"
    r"(?:over\s+time|seasonally|month[\s-]over[\s-]month|year[\s-]over[\s-]year|quarter[\s-]over[\s-]quarter|in\s+q[1-4])\b|"
    r"\b(?:seasonal|seasonality|cyclical)\s+(?:pattern|trend|spike|effect|variation)\b",
    re.I,
)
_NORMAL_DIST_RE = re.compile(
    r"\b(?:normally\s+distributed|follows?\s+a\s+normal\s+distribution|bell[\s-]shaped\s+distribution)\b",
    re.I,
)
_SKEW_POS_RE = re.compile(r"\b(?:right[\s-]skewed|positively\s+skewed)\b", re.I)
_SKEW_NEG_RE = re.compile(r"\b(?:left[\s-]skewed|negatively\s+skewed)\b", re.I)
_OUTLIER_CLAIM_RE = re.compile(
    r"\b(?:contains?|has|have|shows?|exhibits?)\s+(?:severe|extreme|significant|major|many|multiple|notable|clear)?\s*(?:outliers?|anomalies)\b|"
    r"\b(?:severe|extreme|significant|major)\s+(?:outliers?|anomalies)\b",
    re.I,
)
_SUPERLATIVE_RANK_RE = re.compile(
    r"\b(?:has|have|generated|recorded|achieved|shows?)\s+the\s+"
    r"(?:highest|lowest|largest|smallest|most|least|best|worst)\s+"
    r"(?:average\s+|mean\s+|median\s+|total\s+)?[A-Za-z_]+\b|"
    r"\b(?:dominates?|leads?|outperforms?)\s+(?:all\s+other\s+)?"
    r"(?:regions?|categories?|segments?|groups?|markets?|channels?|sales|revenue)\b|"
    r"\bis\s+the\s+(?:strongest|top|most\s+important|primary|leading|best|weakest|least\s+important)\s+"
    r"(?:predictor|feature|driver|factor|variable|contributor|performer|region|segment|category)\b",
    re.I,
)
_DEPLOYMENT_OVERCLAIM_RE = re.compile(
    r"\bready\s+for\s+(?:production|deployment|live\s+use|real[\s-]world\s+decisions?)\b|"
    r"\bproduction[\s-]ready\b|"
    r"\bsafe\s+to\s+deploy\b|"
    r"\bvalidated\s+for\s+(?:production|real[\s-]world\s+decisions?)\b|"
    r"\bapproved\s+for\s+(?:production|deployment)\b",
    re.I,
)
_SIGNIFICANCE_OVERCLAIM_RE = re.compile(
    r"\bstatistically\s+significant\b|"
    r"\bhighly\s+significant\s+(?:result|effect|difference|relationship)\b|"
    r"\bgeneralizes?\s+well\s+to\s+(?:unseen|future|new|production)\s+data\b",
    re.I,
)
_QUALITATIVE_ACCURACY_PRAISE_RE = re.compile(
    r"\b(?:strong|high|excellent|impressive|superior|good)\s+accuracy\b",
    re.I,
)
_QUALITATIVE_PERFORMANCE_PRAISE_RE = re.compile(
    r"\b(?:strong|excellent|high|impressive|good)\s+(?:model\s+)?performance\b|"
    r"\bperforms?\s+(?:very\s+)?well\b",
    re.I,
)
_EXTERNAL_ATTRIBUTION_RE = re.compile(
    r"\b(?:due\s+to|driven\s+by|explained\s+by|attributed\s+to|stems?\s+from|results?\s+from)\s+"
    r"(?:macroeconomic|market\s+conditions|inflation|customer\s+churn|customer\s+dissatisfaction|"
    r"poor\s+support|pricing\s+changes?|competitor\w*|supply\s+chain|marketing\s+campaigns?|"
    r"economic\s+downturn|holiday\s+demand|weather|external\s+factors)\b",
    re.I,
)
_HOLDOUT_DONE_RE = re.compile(
    r"\bholdout\s+(?:evaluation|testing)\s+(?:passed|succeeded|completed|confirmed)\b|"
    r"\bmodel\s+(?:was|has\s+been)\s+(?:finalized|selected\s+and\s+approved|locked\s+for\s+deployment)\b",
    re.I,
)
_COL_COMPARE_GT_RE = re.compile(
    r"\b([A-Za-z][A-Za-z0-9_]{0,63})\s+(?:is|was)\s+(?:higher|greater|larger|above)\s+than\s+(?:the\s+)?([A-Za-z][A-Za-z0-9_]{0,63})\b",
    re.I,
)
_COL_COMPARE_LT_RE = re.compile(
    r"\b([A-Za-z][A-Za-z0-9_]{0,63})\s+(?:is|was)\s+(?:lower|smaller|less|below)\s+than\s+(?:the\s+)?([A-Za-z][A-Za-z0-9_]{0,63})\b",
    re.I,
)

_SAFE_TERMS = frozenset((
    "classification",
    "regression",
    "random",
    "time",
    "group",
    "macro f1",
    "f1_macro",
    "mae",
    "rmse",
    "r2",
    "roc_auc",
    "accuracy",
    "trim_whitespace",
    "median",
    "mean",
    "sum",
    "min",
    "max",
    "pearson",
    "spearman",
    "master_analyst",
    "master_scientist",
    "holdout",
    "local_computed_rules",
    "warning",
    "review",
    "mode",
    "dataset_version",
    "row_count",
    "column_count",
    "missing_cells",
    "duplicate_rows",
    "evidence",
    "summary",
    "overview",
    "rows",
    "columns",
    "missing",
))


_UNIT_MEASURED_IN_RE = re.compile(
    r"\b(?:measured|denominated|expressed|recorded|reported|priced|stored|valued|billed|quoted)\s+in\s+(?:US\s+)?([$€£¥₹]|[A-Za-z]{2,20})\b",
    re.I,
)
_STANDALONE_UNIT_RE = re.compile(
    r"\b(USD|ZAR|EUR|GBP|JPY|INR|CAD|AUD|CHF|CNY|NZD|SGD|HKD|"
    r"dollars?|cents?|rands?|euros?|pounds?|sterling|yen|rupees?|yuan|"
    r"kilograms?|grams?|meters?|metres?|kilometers?|kilometres?|miles?|"
    r"hours?|minutes?|seconds?|thousands?|millions?|billions?)\b",
    re.I,
)
_UNIT_SKIP_WORDS = frozenset((
    "percent", "percentage", "pct", "rows", "row", "columns", "column", "cells",
    "cell", "values", "value", "records", "record", "counts", "count", "units",
    "unit", "points", "point", "decimal", "integer", "float", "string", "text",
    "detail", "full", "total", "general", "place", "order", "advance", "mind",
    "fact", "part", "turn", "line", "case", "time", "format", "memory", "this",
    "that", "the", "a", "an", "each", "both", "all", "table", "dataset", "data",
    "file", "summary", "report", "evidence", "section", "mode", "version",
))
_PII_SENSITIVE_RE = re.compile(
    r"\b(?:confidential|personally\s+identifiable|pii|customer\s+addresses?|"
    r"home\s+addresses?|mailing\s+addresses?|street\s+addresses?|email\s+addresses?|"
    r"phone\s+numbers?|telephone\s+numbers?|social\s+security|ssn|credit\s+cards?|"
    r"bank\s+accounts?|iban|passwords?|credentials?|secret\s+keys?|api\s+keys?|"
    r"medical\s+records?|patient\s+records?|health\s+records?|demographic\s+data)\b",
    re.I,
)
_DATASET_CONTENT_RE = re.compile(
    r"\b(?:the\s+|this\s+|working\s+)?(?:dataset|table|data|file|records?|rows?)\s+"
    r"(?:contains?|includes?|holds?|stores?|tracks?|covers?|consists?\s+of|is\s+composed\s+of|represents?)\s+"
    r"([^.;!?\n]{2,140})",
    re.I,
)
_PROVENANCE_ASSERT_RE = re.compile(
    r"\b(?:collected|sourced|exported|gathered|sampled|obtained|pulled|derived|scraped|downloaded|extracted)\s+"
    r"from\s+([^.;!?\n]{2,100})",
    re.I,
)
_TIMEFRAME_SCOPE_RE = re.compile(
    r"\b(?:covers?|spans?)\s+(?:the\s+)?(?:period|year|years|months?|quarter|quarters|q[1-4]|(?:19|20)\d{2})\b",
    re.I,
)
_GEO_SCOPE_RE = re.compile(
    r"\bfrom\s+(?:North\s+America|South\s+America|Europe|Asia|Africa|Oceania|"
    r"South\s+Africa|the\s+United\s+States|the\s+US|USA|the\s+UK|United\s+Kingdom|"
    r"Canada|Australia|Germany|France|China|India|Japan|Brazil)\b",
    re.I,
)
_COL_SEMANTIC_ASSERT_RE = re.compile(
    r"\b[\"`']?([A-Za-z][A-Za-z0-9_]{1,63})[\"`']?\s+"
    r"(?:represents?|indicates?|reflects?|measures?|tracks?|denotes?|stores?|captures?|means?)\s+"
    r"([^.;!?\n]{2,120})",
    re.I,
)
_CONTENT_SAFE_TOKENS = frozenset((
    "a", "an", "the", "and", "or", "with", "without", "of", "in", "on", "at", "for",
    "to", "by", "from", "as", "is", "are", "was", "were", "be", "been", "that", "which",
    "this", "these", "those", "it", "its", "their", "total", "overall", "working",
    "current", "dataset", "data", "table", "file", "version", "row", "rows", "record",
    "records", "entry", "entries", "observation", "observations", "sample", "samples",
    "column", "columns", "col", "cols", "field", "fields", "feature", "features",
    "predictor", "predictors", "variable", "variables", "target", "targets",
    "cell", "cells", "value", "values", "missing", "missingness", "blank", "blanks",
    "null", "nulls", "duplicate", "duplicates", "exact", "unique", "distinct",
    "numeric", "numerical", "categorical", "boolean", "datetime", "string", "text",
    "metric", "metrics", "model", "models", "result", "results", "finding", "findings",
    "issue", "issues", "proposal", "proposals", "step", "steps", "group", "groups",
    "class", "classes", "category", "categories", "split", "fold", "folds", "holdout",
    "baseline", "mean", "median", "min", "max", "std", "sum", "count", "counts",
    "percent", "percentage", "rate", "ratio", "score", "scores", "zero", "no", "none",
    "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
    "all", "both", "only", "some", "each", "every", "single", "multiple", "several",
    "many", "few", "more", "less", "most", "least", "consisting", "including",
    "containing", "mostly", "primarily", "mainly", "about", "approximately", "around",
    "up", "over", "under", "between", "across", "per", "also", "still", "yet", "not",
    "information", "details", "attributes", "properties", "entries", "data",
    "whitespace", "formatting", "case", "outlier", "outliers", "summary", "overview",
))
_STRUCTURAL_PROVENANCE_WORDS = frozenset((
    "working dataset", "dataset", "evidence", "aggregate", "aggregates", "summary",
    "profile", "provided evidence", "current version", "training fold", "training folds",
    "training data", "development split", "holdout", "held-out", "csv", "xlsx",
    "saved report", "quality audit",
))


@dataclass(frozen=True)
class TypedFact:
    kind: str
    subject: str
    predicate: str
    value: Any
    unit: str | None = None
    dataset_version: int | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "subject": self.subject,
            "predicate": self.predicate,
            "value": self.value,
            "unit": self.unit,
            "dataset_version": self.dataset_version,
        }


@dataclass(frozen=True)
class VerificationResult:
    verified: bool
    checked_numbers: int
    unsupported_numbers: list[str]
    unsupported_entities: list[str]
    reason: str | None
    checked_bindings: int = 0
    mismatched_bindings: list[str] = field(default_factory=list)
    contradictions: list[str] = field(default_factory=list)
    grounding_status: str = "verified_facts"
    grounding_scope: str = "bounded_evidence_fact_check"
    typed_facts_matched: int = 0
    unsupported_assertions: list[str] = field(default_factory=list)


def _normalize_text(text: str) -> str:
    return text.replace("\u2212", "-").replace("\u2013", "-")


def _is_pct_key(key: str | None) -> bool:
    if not key:
        return False
    low = key.lower()
    return any(tok in low for tok in _PCT_KEY_TOKENS)


def _add_signed_variants(target: set[float], value: float) -> None:
    """Record ONLY signed value and rounded variants — never abs(value) or -value."""
    if not math.isfinite(value):
        return
    target.add(value)
    for digits in (0, 1, 2, 3, 4):
        rounded = round(value, digits)
        # Avoid negative zero ambiguity
        target.add(0.0 if rounded == 0.0 else rounded)


def _collect_evidence_numbers(
    obj: Any,
    num_out: set[float],
    pct_out: set[float],
    *,
    key_name: str | None = None,
) -> None:
    if isinstance(obj, bool):
        return
    if isinstance(obj, int):
        fv = float(obj)
        if _is_pct_key(key_name):
            _add_signed_variants(pct_out, fv)
            _add_signed_variants(num_out, fv)
        else:
            _add_signed_variants(num_out, fv)
            # Only exact 0 missing cells implies 0.0% missingness.
            if key_name and key_name.lower() in ("missing_cells", "missing_count", "duplicate_rows") and obj == 0:
                _add_signed_variants(pct_out, 0.0)
    elif isinstance(obj, float):
        if not math.isfinite(obj):
            return
        if _is_pct_key(key_name):
            _add_signed_variants(pct_out, obj)
            _add_signed_variants(num_out, obj)
        else:
            _add_signed_variants(num_out, obj)
            # Non-integer ratios in (-1, 1) (excluding 0) map to signed percentages.
            if 0.0 < abs(obj) < 1.0:
                _add_signed_variants(pct_out, obj * 100.0)
    elif isinstance(obj, dict):
        # Compute derived exact percentages when row/column/missing counts coexist.
        rows = obj.get("row_count", obj.get("rows"))
        cols = obj.get("column_count", obj.get("columns_count"))
        miss = obj.get("missing_cells", obj.get("missing_total"))
        if (
            isinstance(rows, int) and not isinstance(rows, bool) and rows > 0
            and isinstance(cols, int) and not isinstance(cols, bool) and cols > 0
            and isinstance(miss, int) and not isinstance(miss, bool) and miss >= 0
        ):
            _add_signed_variants(pct_out, (miss / float(rows * cols)) * 100.0)
        raw_cols = obj.get("columns")
        if isinstance(raw_cols, (list, tuple)):
            for col_item in raw_cols:
                if (
                    isinstance(col_item, dict)
                    and isinstance(rows, int) and not isinstance(rows, bool) and rows > 0
                ):
                    cm = col_item.get("missing_count", col_item.get("missing"))
                    if isinstance(cm, int) and not isinstance(cm, bool) and cm >= 0:
                        _add_signed_variants(pct_out, (cm / float(rows)) * 100.0)
        for k, v in obj.items():
            _collect_evidence_numbers(v, num_out, pct_out, key_name=str(k))
    elif isinstance(obj, (list, tuple, set)):
        for item in obj:
            _collect_evidence_numbers(item, num_out, pct_out, key_name=key_name)


def _extract_dataset_version(evidence: Any) -> int | None:
    if not isinstance(evidence, dict):
        return None
    for k in ("dataset_version", "version"):
        v = evidence.get(k)
        if isinstance(v, int) and not isinstance(v, bool) and v >= 0:
            return v
    for nested_key in ("overview", "summary", "profile"):
        nested = evidence.get(nested_key)
        if isinstance(nested, dict):
            v = nested.get("dataset_version", nested.get("version"))
            if isinstance(v, int) and not isinstance(v, bool) and v >= 0:
                return v
    return None


def _collect_known_entities(
    evidence: Any,
    extra_columns: set[str] | None = None,
) -> tuple[set[str], set[str]]:
    """Return (all_known_entities_lower, column_names_lower)."""
    known: set[str] = set()
    col_names: set[str] = set()
    if extra_columns:
        for c in extra_columns:
            if isinstance(c, str) and c.strip():
                low = c.strip().lower()
                known.add(low)
                col_names.add(low)
    if not isinstance(evidence, dict):
        return known, col_names

    def _add(val: Any, *, is_col: bool = False) -> None:
        if isinstance(val, str) and val.strip():
            low = _normalize_entity_token(val).lower()
            if not low:
                return
            known.add(low)
            if "_" in low:
                known.add(low.replace("_", " "))
            if is_col:
                col_names.add(low)

    def _collect_schema_keys(obj: Any, depth: int = 0) -> None:
        if depth > 3:
            return
        if isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(k, str) and k.strip():
                    kl = k.strip().lower()
                    known.add(kl)
                    if "_" in kl:
                        known.add(kl.replace("_", " "))
                if kl in ("mode", "gate_type", "status", "task", "split_strategy", "primary_metric_key", "overall_risk") and isinstance(v, str):
                    _add(v)
                elif isinstance(v, dict):
                    _collect_schema_keys(v, depth + 1)
                elif isinstance(v, list):
                    for item in v[:40]:
                        if isinstance(item, dict):
                            _collect_schema_keys(item, depth + 1)

    _collect_schema_keys(evidence)

    raw_ev_cols = evidence.get("columns")
    if isinstance(raw_ev_cols, (list, tuple)):
        for col in raw_ev_cols:
            if isinstance(col, dict):
                _add(col.get("name"), is_col=True)
    for item in evidence.get("quality_findings") or []:
        if isinstance(item, dict):
            _add(item.get("column"), is_col=True)
    for item in evidence.get("computed_patterns") or []:
        if isinstance(item, dict):
            _add(item.get("column"), is_col=True)
    for item in evidence.get("feature_screening") or []:
        if isinstance(item, dict):
            _add(item.get("column"), is_col=True)
    for item in evidence.get("saved_charts") or []:
        if isinstance(item, dict):
            _add(item.get("x"), is_col=True)
            _add(item.get("y"), is_col=True)
            _add(item.get("title"))
    for key in ("target", "split_column", "selected_model", "primary_metric_key", "task", "split_strategy"):
        _add(evidence.get(key), is_col=(key in ("target", "split_column")))

    ms = evidence.get("missingness_summary")
    if isinstance(ms, dict):
        _add(ms.get("column"), is_col=True)

    exp = evidence.get("experiment")
    if isinstance(exp, dict):
        _add(exp.get("target"), is_col=True)
        _add(exp.get("selected_model"))
        _add(exp.get("task"))
        for comp in exp.get("comparison") or []:
            if isinstance(comp, dict):
                _add(comp.get("key"))

    tp = evidence.get("training_plan")
    if isinstance(tp, dict):
        _add(tp.get("target"), is_col=True)
        _add(tp.get("split_column"), is_col=True)
        for feat in tp.get("excluded_features") or []:
            _add(feat, is_col=True)
        for model in tp.get("models") or []:
            _add(model)

    return known, col_names


def _extract_bindings(
    evidence: Any,
) -> tuple[dict[str, set[float]], dict[str, set[float]], dict[str, dict[str, set[float]]], dict[str, dict[str, set[float]]]]:
    """Return (metric_nums, metric_pcts, col_metric_nums, col_metric_pcts)."""
    m_nums: dict[str, set[float]] = {}
    m_pcts: dict[str, set[float]] = {}
    c_nums: dict[str, dict[str, set[float]]] = {}
    c_pcts: dict[str, dict[str, set[float]]] = {}

    def _rec(canon: str, val: Any, col: str | None = None, *, is_pct: bool = False) -> None:
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            return
        fv = float(val)
        if not math.isfinite(fv):
            return
        if is_pct:
            _add_signed_variants(m_pcts.setdefault(canon, set()), fv)
            if col:
                _add_signed_variants(c_pcts.setdefault(col, {}).setdefault(canon, set()), fv)
        else:
            _add_signed_variants(m_nums.setdefault(canon, set()), fv)
            if col:
                _add_signed_variants(c_nums.setdefault(col, {}).setdefault(canon, set()), fv)
            if isinstance(val, float) and 0.0 < abs(fv) < 1.0:
                _add_signed_variants(m_pcts.setdefault(canon, set()), fv * 100.0)
                if col:
                    _add_signed_variants(c_pcts.setdefault(col, {}).setdefault(canon, set()), fv * 100.0)
            if isinstance(val, int) and val == 0 and canon in ("missing_cells", "duplicate_rows"):
                _add_signed_variants(m_pcts.setdefault(canon, set()), 0.0)
                if col:
                    _add_signed_variants(c_pcts.setdefault(col, {}).setdefault(canon, set()), 0.0)

    def _walk(obj: Any, col: str | None = None) -> None:
        if not isinstance(obj, dict):
            return
        local_col = col
        if isinstance(obj.get("name"), str) and obj.get("name").strip():
            # Only treat as column dict when it carries column-like stats
            if any(k in obj for k in ("missing", "missing_count", "missing_pct", "unique_count", "mean", "median", "kind", "dtype")):
                local_col = obj["name"].strip().lower()
        elif isinstance(obj.get("column"), str) and obj.get("column").strip():
            local_col = obj["column"].strip().lower()

        rows = obj.get("row_count", obj.get("rows"))
        cols = obj.get("column_count", obj.get("columns_count"))
        miss = obj.get("missing_cells", obj.get("missing_total"))
        if (
            isinstance(rows, int) and not isinstance(rows, bool) and rows > 0
            and isinstance(cols, int) and not isinstance(cols, bool) and cols > 0
            and isinstance(miss, int) and not isinstance(miss, bool) and miss >= 0
        ):
            _rec("missing_cells", (miss / float(rows * cols)) * 100.0, None, is_pct=True)

        # Compute per-column missingness percentages matching _collect_evidence_numbers().
        raw_cols = obj.get("columns")
        if (
            isinstance(raw_cols, (list, tuple))
            and isinstance(rows, int) and not isinstance(rows, bool) and rows > 0
        ):
            for col_item in raw_cols:
                if isinstance(col_item, dict) and isinstance(col_item.get("name"), str) and col_item["name"].strip():
                    cm = col_item.get("missing_count", col_item.get("missing"))
                    if isinstance(cm, int) and not isinstance(cm, bool) and cm >= 0:
                        _rec("missing_cells", (cm / float(rows)) * 100.0, col_item["name"].strip().lower(), is_pct=True)

        for k, v in obj.items():
            kl = str(k).lower()
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                if kl in _LABEL_TO_CANONICAL:
                    _rec(_LABEL_TO_CANONICAL[kl], v, local_col, is_pct=_is_pct_key(kl))
                elif kl in ("missing_pct", "missing_percent"):
                    _rec("missing_cells", v, local_col, is_pct=True)
                elif kl.startswith("total_") and kl[6:] and kl[6:] not in _COUNT_NOUN_TARGETS:
                    # Explicit pre-computed total_<column> aggregate
                    _rec("sum", v, kl[6:], is_pct=False)
                elif kl == "total" and local_col and local_col not in _COUNT_NOUN_TARGETS:
                    _rec("sum", v, local_col, is_pct=False)
            elif isinstance(v, dict):
                _walk(v, local_col)
            elif isinstance(v, list):
                for item in v:
                    if isinstance(item, dict):
                        _walk(item, local_col if kl not in ("columns", "feature_screening", "quality_findings") else None)

    _walk(evidence)
    return m_nums, m_pcts, c_nums, c_pcts


def _same_sign(a: float, b: float) -> bool:
    if a == 0.0 or b == 0.0:
        return True
    return (a > 0.0) == (b > 0.0)


def _value_matches(value: float, is_percent: bool, pool: set[float]) -> bool:
    if not pool:
        return False
    for ref in pool:
        if not _same_sign(value, ref):
            continue
        if is_percent:
            tol = max(0.05, 0.005 * abs(ref)) if abs(ref) >= 1.0 else 0.05
        elif 0.0 < abs(ref) <= 1.0 and 0.0 < abs(value) <= 1.0:
            tol = 0.015
        elif abs(ref) < 10.0:
            tol = 0.05
        else:
            tol = max(0.05, 0.005 * abs(ref))
        if abs(value - ref) <= tol:
            return True
    return False


def _is_negated(clause: str, match_start: int) -> bool:
    sub = re.split(
        r"(?:\b(?:and|but|yet|however|while|whereas)\b|,)",
        clause[:match_start],
        flags=re.I,
    )[-1]
    return bool(_NEGATION_RE.search(sub[-65:]))


def _evidence_has_signal(evidence: Any, tokens: tuple[str, ...]) -> bool:
    """Return True if any non-empty key or string value in evidence matches a signal token."""
    token_set = tuple(t.lower() for t in tokens)

    def _matches_token(text: str) -> bool:
        low = text.lower()
        return any(tok in low for tok in token_set)

    def _walk(obj: Any, depth: int = 0) -> bool:
        if depth > 4:
            return False
        if isinstance(obj, dict):
            for k, v in obj.items():
                ks = str(k)
                if _matches_token(ks):
                    if v not in (None, False, "", [], {}):
                        return True
                if isinstance(v, (dict, list, tuple)):
                    if _walk(v, depth + 1):
                        return True
                elif isinstance(v, str) and v.strip() and _matches_token(v):
                    return True
        elif isinstance(obj, (list, tuple)):
            for item in obj[:60]:
                if isinstance(item, dict):
                    if _walk(item, depth + 1):
                        return True
                elif isinstance(item, str) and item.strip() and _matches_token(item):
                    return True
        return False

    return _walk(evidence)


def _evidence_text_lower(evidence: Any) -> str:
    """Bounded lowercase text snapshot of evidence values for attribution checks."""
    parts: list[str] = []

    def _walk(obj: Any, depth: int = 0) -> None:
        if depth > 4 or len(parts) > 200:
            return
        if isinstance(obj, str):
            if obj.strip():
                parts.append(obj.lower())
        elif isinstance(obj, dict):
            for k, v in obj.items():
                parts.append(str(k).lower())
                _walk(v, depth + 1)
        elif isinstance(obj, (list, tuple)):
            for item in obj[:60]:
                _walk(item, depth + 1)

    _walk(evidence)
    return " ".join(parts)


def _strip_benign_markers(text: str) -> str:
    cleaned = _LIST_PREFIX_RE.sub("", text)
    cleaned = _VERSION_TAG_RE.sub("", cleaned)
    cleaned = _MODEL_TAG_RE.sub("", cleaned)
    return cleaned


def _normalize_entity_token(token: str) -> str:
    t = token.strip().strip(".,;:!?()[]")
    if t.endswith(("'s", "\u2019s")) and len(t) > 2:
        t = t[:-2]
    return t.strip().strip(".,;:!?()[]")


def _looks_like_entity(token: str) -> bool:
    t = _normalize_entity_token(token)
    if not t or len(t) > 80:
        return False
    if any(ch in t for ch in ".!?"):
        return False
    if len(t.split()) >= 5:
        return False
    return True


def _extract_flag(evidence: Any, keys: tuple[str, ...]) -> bool | None:
    if not isinstance(evidence, dict):
        return None
    for k in keys:
        if isinstance(evidence.get(k), bool):
            return evidence[k]
    for sub_k in ("experiment", "gate", "evaluation", "holdout", "summary"):
        sub = evidence.get(sub_k)
        if isinstance(sub, dict):
            res = _extract_flag(sub, keys)
            if res is not None:
                return res
    return None


def extract_typed_facts(evidence: Any) -> list[TypedFact]:
    """Extract deterministic, typed evidence-backed facts without inferring unstated claims."""
    if not isinstance(evidence, dict):
        return []
    ver = _extract_dataset_version(evidence)
    facts: list[TypedFact] = []
    seen: set[tuple[str, str, str, Any]] = set()

    def _add(kind: str, subject: str, predicate: str, value: Any, unit: str | None = None) -> None:
        if value is None or isinstance(value, bool):
            return
        if isinstance(value, float) and not math.isfinite(value):
            return
        key = (kind, subject, predicate, value)
        if key in seen or len(facts) >= 64:
            return
        seen.add(key)
        facts.append(TypedFact(kind=kind, subject=subject, predicate=predicate, value=value, unit=unit, dataset_version=ver))

    for key, pred in (
        ("row_count", "row_count"),
        ("rows", "row_count"),
        ("column_count", "column_count"),
        ("missing_cells", "missing_cells"),
        ("duplicate_rows", "duplicate_rows"),
        ("exact_duplicates", "duplicate_rows"),
    ):
        v = evidence.get(key)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            _add("dataset_count", "dataset", pred, v)

    ov = evidence.get("overview")
    if isinstance(ov, dict):
        for key, pred in (
            ("row_count", "row_count"),
            ("rows", "row_count"),
            ("column_count", "column_count"),
            ("missing_cells", "missing_cells"),
            ("duplicate_rows", "duplicate_rows"),
        ):
            v = ov.get(key)
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                _add("dataset_count", "dataset", pred, v)

    raw_cols = evidence.get("columns")
    if isinstance(raw_cols, (list, tuple)):
        for col in raw_cols[:24]:
            if not isinstance(col, dict) or not isinstance(col.get("name"), str):
                continue
            cname = col["name"].strip()
            for stat_k in ("mean", "median", "min", "max", "std", "sum", "unique_count", "missing_count", "missing"):
                v = col.get(stat_k)
                if isinstance(v, (int, float)) and not isinstance(v, bool):
                    _add("column_stat", cname, "missing_count" if stat_k == "missing" else stat_k, v)
            mp = col.get("missing_pct")
            if isinstance(mp, (int, float)) and not isinstance(mp, bool):
                _add("column_stat", cname, "missing_pct", mp, unit="%")

    exp = evidence.get("experiment")
    if isinstance(exp, dict):
        model_subj = str(exp.get("selected_model") or "model")
        metrics = exp.get("metrics")
        if isinstance(metrics, dict):
            for mk, mv in metrics.items():
                if isinstance(mv, (int, float)) and not isinstance(mv, bool):
                    _add("model_metric", model_subj, str(mk), mv)

    return facts


def render_typed_facts(evidence: Any) -> str:
    """Deterministically render grounded plain-English sentences strictly from typed facts."""
    facts = extract_typed_facts(evidence)
    if not facts:
        return "No typed quantitative facts are available in the provided evidence."
    ds_map = {f.predicate: f.value for f in facts if f.kind == "dataset_count"}
    ver = _extract_dataset_version(evidence)
    parts: list[str] = []
    if ds_map:
        ver_label = f"v{ver}" if ver is not None else "current"
        clauses = []
        if "row_count" in ds_map:
            clauses.append(f"{ds_map['row_count']} rows")
        if "column_count" in ds_map:
            clauses.append(f"{ds_map['column_count']} columns")
        if "missing_cells" in ds_map:
            clauses.append(f"{ds_map['missing_cells']} missing cells")
        if "duplicate_rows" in ds_map:
            clauses.append(f"{ds_map['duplicate_rows']} exact duplicate rows")
        if clauses:
            parts.append(f"Working dataset {ver_label} has " + ", ".join(clauses) + ".")
    by_col: dict[str, list[TypedFact]] = {}
    for f in facts:
        if f.kind == "column_stat":
            by_col.setdefault(f.subject, []).append(f)
    for cname, cfacts in list(by_col.items())[:8]:
        stat_strs = [f"{cf.predicate}={cf.value}{cf.unit or ''}" for cf in cfacts[:4]]
        parts.append(f'Column "{cname}": ' + ", ".join(stat_strs) + ".")
    for f in facts:
        if f.kind == "model_metric":
            parts.append(f"Model {f.subject} {f.predicate} is {f.value}.")
    return " ".join(parts)


def _collect_evidence_units(evidence: Any) -> set[str]:
    """Collect explicit currency and unit markers present in evidence keys/values/metadata."""
    found = _collect_evidence_currencies(evidence)
    text = _evidence_text_lower(evidence)
    for unit_tok in (
        "kilogram", "kilograms", "kg", "gram", "grams", "meter", "meters", "metre", "metres",
        "kilometer", "kilometers", "kilometre", "kilometres", "km", "mile", "miles",
        "hour", "hours", "minute", "minutes", "second", "seconds",
        "thousand", "thousands", "million", "millions", "billion", "billions",
        "usd", "zar", "eur", "gbp", "jpy", "inr", "cad", "aud", "chf", "cny", "nzd", "sgd", "hkd",
        "dollar", "dollars", "cent", "cents", "rand", "rands", "euro", "euros", "pound", "pounds",
        "sterling", "yen", "rupee", "rupees", "yuan", "currency",
    ):
        if re.search(rf"(?<![A-Za-z0-9_]){re.escape(unit_tok)}(?![A-Za-z0-9_])", text):
            found.add(unit_tok)
            mapped = _CURRENCY_ALIAS_MAP.get(unit_tok)
            if mapped:
                found.add(mapped)
    return found


def _check_unsupported_factual_assertions(
    text: str,
    evidence: dict[str, Any],
    col_names: set[str],
    known_entities: set[str],
) -> list[str]:
    """Fail closed on number-free unit, content/PII, provenance, scope & column-semantic claims."""
    issues: list[str] = []
    ev_text = _evidence_text_lower(evidence)
    ev_units = _collect_evidence_units(evidence)
    ev_has_currency = "currency" in ev_units

    def _add(tag: str) -> None:
        if tag not in issues:
            issues.append(tag)

    def _unit_evidenced(raw_unit: str) -> bool:
        low = raw_unit.strip().lower()
        if not low or low in _UNIT_SKIP_WORDS:
            return True
        if low in ev_units:
            return True
        mapped = _CURRENCY_ALIAS_MAP.get(low)
        if mapped and (mapped in ev_units or ev_has_currency):
            return True
        if mapped == "usd_or_dollar" and ("usd" in ev_units or "usd_or_dollar" in ev_units):
            return True
        return False

    def _strip_evidenced_tokens(phrase: str) -> list[str]:
        low = phrase.lower()
        low = _VERSION_TAG_RE.sub(" ", low)
        low = _NUMBER_RE.sub(" ", low)
        low = re.sub(r"[\"`'(),:;]+", " ", low)
        # Remove known column names and multi-word entities verbatim.
        for col in sorted(col_names, key=len, reverse=True):
            low = re.sub(rf"(?<![A-Za-z0-9_]){re.escape(col)}(?![A-Za-z0-9_])", " ", low)
        leftover: list[str] = []
        for tok in low.split():
            t = tok.strip(".-_/\\")
            if not t or len(t) <= 1:
                continue
            if t in _CONTENT_SAFE_TOKENS or t in _SAFE_TERMS or t in col_names or t in known_entities:
                continue
            if re.search(rf"(?<![A-Za-z0-9_]){re.escape(t)}(?![A-Za-z0-9_])", ev_text):
                continue
            leftover.append(t)
        return leftover

    for clause in _CLAUSE_SPLIT_RE.split(text):
        clause = clause.strip()
        if not clause:
            continue

        # 1. Number-free unit / currency / scale assertions ("Revenue is measured in USD.")
        for m in _UNIT_MEASURED_IN_RE.finditer(clause):
            if _is_negated(clause, m.start()):
                continue
            raw_u = m.group(1)
            if not _unit_evidenced(raw_u):
                _add(f"unsupported_unit_assertion:{raw_u}")

        for m in _STANDALONE_UNIT_RE.finditer(clause):
            if _is_negated(clause, m.start()):
                continue
            raw_u = m.group(1)
            if not _unit_evidenced(raw_u):
                _add(f"unsupported_unit_assertion:{raw_u}")

        # 2. Standalone PII / confidentiality claims ("confidential customer addresses")
        for m in _PII_SENSITIVE_RE.finditer(clause):
            if _is_negated(clause, m.start()):
                continue
            phrase = m.group(0).lower()
            if phrase not in ev_text:
                _add("unsupported_content_assertion:sensitive_or_pii")

        # 3. Declarative dataset content assertions ("The dataset contains confidential customer addresses.")
        for m in _DATASET_CONTENT_RE.finditer(clause):
            if _is_negated(clause, m.start()):
                continue
            leftover = _strip_evidenced_tokens(m.group(1))
            if _evidence_has_signal(evidence, ("date", "timestamp", "period", "year", "month", "quarter", "time_range", "start_date", "end_date")):
                leftover = [t for t in leftover if t not in ("year", "years", "month", "months", "quarter", "quarters", "period", "periods", "time")]
            if leftover:
                _add(f"unsupported_content_assertion:{'_'.join(leftover[:3])}")

        # 4. Provenance / collection-method assertions ("Collected from Salesforce")
        for m in _PROVENANCE_ASSERT_RE.finditer(clause):
            if _is_negated(clause, m.start()):
                continue
            target = m.group(1).strip().lower()
            if any(p in target for p in _STRUCTURAL_PROVENANCE_WORDS):
                continue
            leftover = _strip_evidenced_tokens(target)
            if leftover:
                _add(f"unsupported_provenance_assertion:{'_'.join(leftover[:3])}")

        # 5. Timeframe & geographic scope assertions
        for m in _TIMEFRAME_SCOPE_RE.finditer(clause):
            if _is_negated(clause, m.start()):
                continue
            if not _evidence_has_signal(evidence, ("date", "timestamp", "period", "year", "month", "quarter", "time_range", "start_date", "end_date")):
                _add("unsupported_scope_assertion:timeframe")
        for m in _GEO_SCOPE_RE.finditer(clause):
            if _is_negated(clause, m.start()):
                continue
            geo = re.sub(r"^from\s+", "", m.group(0), flags=re.I).lower()
            if geo not in ev_text:
                _add(f"unsupported_scope_assertion:{geo.replace(' ', '_')}")

        # 6. Ungrounded column semantic definitions ("Score represents customer satisfaction.")
        for m in _COL_SEMANTIC_ASSERT_RE.finditer(clause):
            if _is_negated(clause, m.start()):
                continue
            col_tok = m.group(1).lower()
            if col_tok not in col_names:
                continue
            rest = m.group(2).strip()
            # Exempt bare numeric measurements like "Score measures 20.0" or "Score represents 6.25% of rows".
            leftover = _strip_evidenced_tokens(rest)
            if leftover:
                _add(f"unsupported_semantic_assertion:{col_tok}")

    return issues


def _check_qualitative(
    text: str,
    evidence: dict[str, Any],
    m_nums: dict[str, set[float]],
    c_nums: dict[str, dict[str, set[float]]],
) -> list[str]:
    contradictions: list[str] = []
    clauses = [c.strip() for c in _CLAUSE_SPLIT_RE.split(text) if c.strip()]

    beats_flag = _extract_flag(evidence, ("beats_heldout_baseline", "beats_dev_baseline", "beats_baseline"))
    missing_vals = m_nums.get("missing_cells") or set()
    dup_vals = m_nums.get("duplicate_rows") or set()
    top_has_missing = any(v > 0 for v in (
        evidence.get("missing_cells", evidence.get("missing_total"))
        if isinstance(evidence, dict) else None,
    ) if isinstance(v, (int, float)) and not isinstance(v, bool))
    top_has_dups = any(v > 0 for v in (
        evidence.get("duplicate_rows", evidence.get("exact_duplicates"))
        if isinstance(evidence, dict) else None,
    ) if isinstance(v, (int, float)) and not isinstance(v, bool))
    if not top_has_missing and isinstance(evidence, dict):
        ov = evidence.get("overview")
        if isinstance(ov, dict) and isinstance(ov.get("missing_cells"), (int, float)) and ov["missing_cells"] > 0:
            top_has_missing = True
    if not top_has_dups and isinstance(evidence, dict):
        ov = evidence.get("overview")
        if isinstance(ov, dict) and isinstance(ov.get("duplicate_rows"), (int, float)) and ov["duplicate_rows"] > 0:
            top_has_dups = True

    def _mean_median_direction(d: dict[str, set[float]]) -> str | None:
        means = d.get("mean")
        meds = d.get("median")
        if means and meds and len(means) >= 1 and len(meds) >= 1:
            # Take representative unrounded values (highest precision)
            mv = max(means, key=lambda x: len(str(x)))
            mdv = max(meds, key=lambda x: len(str(x)))
            if mv > mdv:
                return "gt"
            if mv < mdv:
                return "lt"
        return None

    for clause in clauses:
        # 1. Baseline comparison direction
        if beats_flag is False:
            m = _BASELINE_BEAT_RE.search(clause)
            if m and not _is_negated(clause, m.start()):
                contradictions.append("reversed_baseline_conclusion:claimed_beats_when_false")
        elif beats_flag is True:
            if _BASELINE_NOT_BEAT_RE.search(clause):
                contradictions.append("reversed_baseline_conclusion:claimed_fails_when_true")

        # 2. Missingness presence/absence contradiction (bidirectional, sub-clause scoped).
        sub_clauses = re.split(
            r"(?:\b(?:and|but|yet|however|while|whereas)\b|,)",
            clause,
            flags=re.I,
        )
        for sc in sub_clauses:
            scl = sc.lower()
            m_no = _NO_MISSING_RE.search(sc)
            if m_no:
                sc_cols = [
                    col for col in c_nums
                    if re.search(rf"(?<![A-Za-z0-9_]){re.escape(col)}(?![A-Za-z0-9_])", scl)
                ]
                for col in sc_cols:
                    col_miss = c_nums[col].get("missing_cells") or set()
                    if col_miss and any(v > 0 for v in col_miss) and 0.0 not in col_miss:
                        contradictions.append(f"missingness_contradiction:claimed_no_missing_for_{col}")
                if top_has_missing:
                    zero_col_mentioned = any(
                        0.0 in (c_nums[col].get("missing_cells") or set())
                        for col in sc_cols
                    )
                    if not zero_col_mentioned and ("dataset" in scl or "data" in scl or "table" in scl or "overall" in scl or not c_nums):
                        contradictions.append("missingness_contradiction:claimed_no_missing_when_present")
            m_has = _HAS_MISSING_RE.search(sc)
            if m_has and not _is_negated(sc, m_has.start()):
                sc_cols = [
                    col for col in c_nums
                    if re.search(rf"(?<![A-Za-z0-9_]){re.escape(col)}(?![A-Za-z0-9_])", scl)
                ]
                if len(sc_cols) == 1:
                    col_miss = c_nums[sc_cols[0]].get("missing_cells") or set()
                    if col_miss == {0.0}:
                        contradictions.append(f"missingness_contradiction:claimed_missing_when_zero:{sc_cols[0]}")
                elif not sc_cols and not top_has_missing and missing_vals == {0.0}:
                    contradictions.append("missingness_contradiction:claimed_missing_when_zero")

        # 3. Duplicate rows presence/absence contradiction (bidirectional).
        if top_has_dups and _NO_DUPLICATES_RE.search(clause):
            contradictions.append("duplicate_contradiction:claimed_no_duplicates_when_present")
        m_hd = _HAS_DUPLICATES_RE.search(clause)
        if m_hd and not _is_negated(clause, m_hd.start()) and not top_has_dups and dup_vals == {0.0}:
            contradictions.append("duplicate_contradiction:claimed_duplicates_when_zero")

        # 3b. Claiming dataset is completely clean / no quality issues when issues exist.
        has_quality_findings = bool(evidence.get("quality_findings")) if isinstance(evidence, dict) else False
        if (top_has_missing or top_has_dups or has_quality_findings):
            m_clean = _NO_QUALITY_ISSUES_RE.search(clause)
            if m_clean:
                contradictions.append("quality_contradiction:claimed_clean_when_issues_present")

        # 4. Mean vs median direction reversal
        cl = clause.lower()
        target_stats = None
        mentioned_cols = [col for col in c_nums if re.search(rf"(?<![A-Za-z0-9_]){re.escape(col)}(?![A-Za-z0-9_])", cl)]
        if len(mentioned_cols) == 1:
            target_stats = c_nums[mentioned_cols[0]]
        elif not mentioned_cols:
            target_stats = m_nums
        if target_stats:
            direction = _mean_median_direction(target_stats)
            if direction == "gt" and _MEAN_LT_MEDIAN_RE.search(clause):
                contradictions.append("direction_reversal:claimed_mean_below_median")
            elif direction == "lt" and _MEAN_GT_MEDIAN_RE.search(clause):
                contradictions.append("direction_reversal:claimed_mean_above_median")

        # 4b. Reversed numeric column comparison (<colA> higher/lower than <colB>).
        for comp_re, expect_gt in ((_COL_COMPARE_GT_RE, True), (_COL_COMPARE_LT_RE, False)):
            for m_cmp in comp_re.finditer(clause):
                if _is_negated(clause, m_cmp.start()):
                    continue
                ca = m_cmp.group(1).lower()
                cb = m_cmp.group(2).lower()
                if ca == cb or ca not in c_nums or cb not in c_nums:
                    continue
                ma_set = c_nums[ca].get("mean")
                mb_set = c_nums[cb].get("mean")
                if not ma_set or not mb_set:
                    continue
                ma = max(ma_set, key=lambda x: len(str(x)))
                mb = max(mb_set, key=lambda x: len(str(x)))
                if (expect_gt and ma < mb) or ((not expect_gt) and ma > mb):
                    contradictions.append(f"reversed_column_comparison:{ca}_vs_{cb}")

        # 5. Unsupported causal overclaims
        m_c = _CAUSAL_OVERCLAIM_RE.search(clause)
        if m_c and not _is_negated(clause, m_c.start()):
            contradictions.append("unsupported_causal_claim")

        # 6. Error-free / guarantee overclaims
        m_g = _GUARANTEE_OVERCLAIM_RE.search(clause)
        if m_g and not _is_negated(clause, m_g.start()):
            contradictions.append("unsupported_guarantee_claim")

        # 7. Auto-mutation overclaims
        m_a = _AUTO_MUTATION_OVERCLAIM_RE.search(clause)
        if m_a and not _is_negated(clause, m_a.start()):
            contradictions.append("unsupported_auto_mutation_claim")

        # 8. Unsupported correlation claims
        m_corr = _CORRELATION_CLAIM_RE.search(clause)
        if m_corr and not _is_negated(clause, m_corr.start()):
            if not _evidence_has_signal(evidence, ("correlation", "correlations", "pearson", "spearman")):
                contradictions.append("unsupported_correlation_claim")

        # 9. Unsupported temporal trend / seasonality claims
        m_tr = _TREND_CLAIM_RE.search(clause)
        if m_tr and not _is_negated(clause, m_tr.start()):
            if not _evidence_has_signal(evidence, ("trend", "time_series", "slope", "seasonal", "seasonality")):
                contradictions.append("unsupported_trend_claim")

        # 10. Unsupported normality & skew claims (or reversed skew vs mean/median)
        m_norm = _NORMAL_DIST_RE.search(clause)
        if m_norm and not _is_negated(clause, m_norm.start()):
            if not _evidence_has_signal(evidence, ("normality", "shapiro", "normal_test", "kurtosis")):
                contradictions.append("unsupported_distribution_claim:normality")
        for skew_re, claimed_pos in ((_SKEW_POS_RE, True), (_SKEW_NEG_RE, False)):
            m_sk = skew_re.search(clause)
            if not m_sk or _is_negated(clause, m_sk.start()):
                continue
            direction = _mean_median_direction(target_stats) if target_stats else None
            has_skew_ev = _evidence_has_signal(evidence, ("skew", "skewness"))
            if direction is not None:
                if (claimed_pos and direction != "gt") or ((not claimed_pos) and direction != "lt"):
                    contradictions.append("reversed_skew_claim")
            elif not has_skew_ev:
                contradictions.append("unsupported_distribution_claim:skew")

        # 11. Unsupported outlier / anomaly claims
        m_out = _OUTLIER_CLAIM_RE.search(clause)
        if m_out and not _is_negated(clause, m_out.start()):
            if not _evidence_has_signal(evidence, ("outlier", "outliers", "outliers_total", "anomaly", "anomalies", "iqr")):
                contradictions.append("unsupported_outlier_claim")

        # 12. Unsupported superlative / ranking / feature-importance claims
        m_sup = _SUPERLATIVE_RANK_RE.search(clause)
        if m_sup and not _is_negated(clause, m_sup.start()):
            if not _evidence_has_signal(evidence, ("feature_importances", "feature_screening", "grouped", "group_summary", "top_groups", "comparison", "ranking")):
                contradictions.append("unsupported_ranking_claim")

        # 13. Unsupported production / deployment readiness claims (protects Gate C)
        m_dep = _DEPLOYMENT_OVERCLAIM_RE.search(clause)
        if m_dep and not _is_negated(clause, m_dep.start()):
            contradictions.append("unsupported_deployment_claim")

        # 14. Unsupported statistical significance / generalization claims
        m_sig = _SIGNIFICANCE_OVERCLAIM_RE.search(clause)
        if m_sig and not _is_negated(clause, m_sig.start()):
            if not _evidence_has_signal(evidence, ("p_value", "pvalue", "significance", "confidence_interval")):
                contradictions.append("unsupported_statistical_claim")

        # 15. Unsupported qualitative model-quality praise
        m_acc = _QUALITATIVE_ACCURACY_PRAISE_RE.search(clause)
        if m_acc and not _is_negated(clause, m_acc.start()) and "accuracy" not in m_nums:
            contradictions.append("unsupported_model_quality_claim:accuracy")
        m_perf = _QUALITATIVE_PERFORMANCE_PRAISE_RE.search(clause)
        if m_perf and not _is_negated(clause, m_perf.start()) and beats_flag is False:
            contradictions.append("unsupported_model_quality_claim:contradicts_baseline")

        # 16. Unsupported external business attribution
        m_ext = _EXTERNAL_ATTRIBUTION_RE.search(clause)
        if m_ext and not _is_negated(clause, m_ext.start()):
            ev_text = _evidence_text_lower(evidence)
            if m_ext.group(0).lower() not in ev_text:
                # Also check the attributed noun phrase alone
                noun_part = re.sub(r"^(?:due\s+to|driven\s+by|explained\s+by|attributed\s+to|stems?\s+from|results?\s+from)\s+", "", m_ext.group(0), flags=re.I).lower()
                if noun_part not in ev_text:
                    contradictions.append("unsupported_external_attribution")

        # 17. Fabricated holdout completion / finalized model claim
        m_ho = _HOLDOUT_DONE_RE.search(clause)
        if m_ho and not _is_negated(clause, m_ho.start()):
            has_holdout = _evidence_has_signal(evidence, ("holdout", "final_results", "selected_model"))
            if not has_holdout:
                contradictions.append("unsupported_holdout_claim")

    # Preserve order, deduplicate
    return list(dict.fromkeys(contradictions))


def _parse_num_token(raw_tok: str) -> tuple[float, bool] | None:
    is_pct = raw_tok.endswith("%")
    numeric_str = raw_tok.rstrip("%").replace(",", "")
    try:
        val = float(numeric_str)
    except ValueError:
        return None
    if not math.isfinite(val):
        return None
    return val, is_pct


def _collect_evidence_currencies(evidence: Any) -> set[str]:
    """Return normalized currency markers explicitly evidenced in keys/units/values."""
    found: set[str] = set()

    def _scan_str(s: str) -> None:
        low = s.lower()
        for kw in _CURRENCY_KEYWORDS:
            if len(kw) == 1:
                if kw in low:
                    mapped = _CURRENCY_ALIAS_MAP.get(kw, kw)
                    found.add(mapped)
            elif re.search(rf"(?<![A-Za-z0-9_]){re.escape(kw)}(?![A-Za-z0-9_])", low):
                mapped = _CURRENCY_ALIAS_MAP.get(kw, kw)
                found.add(mapped)

    def _walk(obj: Any, depth: int = 0) -> None:
        if depth > 4:
            return
        if isinstance(obj, str):
            _scan_str(obj)
        elif isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(k, str):
                    _scan_str(k)
                _walk(v, depth + 1)
        elif isinstance(obj, (list, tuple)):
            for item in obj[:60]:
                _walk(item, depth + 1)

    _walk(evidence)
    return found


def _check_currency_units(
    text: str,
    evidence: dict[str, Any],
    m_nums: dict[str, set[float]],
) -> list[str]:
    """Reject currency symbols/codes/words attached to numbers without evidence provenance."""
    ev_curr = _collect_evidence_currencies(evidence)
    has_generic_currency = "currency" in ev_curr
    issues: list[str] = []

    def _flag(raw_unit: str) -> None:
        key = raw_unit.strip().lower()
        canonical = _CURRENCY_ALIAS_MAP.get(key, key)
        if canonical in ev_curr or (has_generic_currency and canonical):
            return
        # Allow us$/ca$/au$/nz$ if exact matching dollar marker present.
        if canonical == "usd_or_dollar" and ("usd" in ev_curr or "usd_or_dollar" in ev_curr):
            return
        tag = f"fabricated_currency_unit:{raw_unit.strip()}"
        if tag not in issues:
            issues.append(tag)

    for m in _CURRENCY_PREFIX_RE.finditer(text):
        sym = re.match(r"(?:US\$|CA\$|AU\$|NZ\$|HK\$|SG\$|[$€£¥₹])", m.group(0), re.I)
        if sym:
            _flag(sym.group(0))
    for m in _RAND_PREFIX_RE.finditer(text):
        tok = m.group(0)
        # Preserve R2 metric notation when R-squared is part of the evidence.
        if tok.lower() == "r2" and ("r2" in m_nums or re.search(r"\br2\b", json_keys := str(evidence.keys()).lower())):
            continue
        _flag("R")
    for m in _CURRENCY_CODE_BEFORE_RE.finditer(text):
        _flag(m.group(1))
    for m in _CURRENCY_UNIT_AFTER_RE.finditer(text):
        _flag(m.group(1))
    return issues


def _find_local_column(
    subclause: str,
    match_start: int,
    match_end: int,
    col_names: set[str],
) -> tuple[str | None, bool]:
    """Return (column_name, is_ambiguous) bound to a metric-number match in a sub-clause."""
    if not col_names:
        return None, False
    hits: list[tuple[int, int, str]] = []
    low = subclause.lower()
    for col in sorted(col_names, key=len, reverse=True):
        for cm in re.finditer(rf"(?<![A-Za-z0-9_]){re.escape(col)}(?![A-Za-z0-9_])", low):
            hits.append((cm.start(), cm.end(), col))
    if not hits:
        return None, False
    # Remove overlapping shorter matches (keep longest match at a span)
    hits.sort(key=lambda h: (h[0], -(h[1] - h[0])))
    deduped: list[tuple[int, int, str]] = []
    for h in hits:
        if deduped and h[0] < deduped[-1][1]:
            continue
        deduped.append(h)

    # 1. Column embedded directly inside the metric-number span (e.g. "mean of Revenue is 10")
    inside = [col for s, e, col in deduped if s >= match_start and e <= match_end]
    if len(inside) == 1:
        return inside[0], False
    if len(inside) > 1:
        return None, True

    # 2. Nearest column immediately preceding match_start in this sub-clause
    before = [(s, e, col) for s, e, col in deduped if e <= match_start]
    if before:
        # Choose rightmost column before the metric match
        return max(before, key=lambda h: h[1])[2], False

    # 3. Nearest column immediately following match_end in this sub-clause
    after = [(s, e, col) for s, e, col in deduped if s >= match_end]
    if after:
        return min(after, key=lambda h: h[0])[2], False

    return None, False


def _check_unquoted_columns(
    cleaned_text: str,
    col_names: set[str],
    known_entities: set[str],
) -> list[str]:
    """Detect unknown unquoted column names referenced in structural column phrasings."""
    if not col_names:
        return []
    unknown: list[str] = []
    for pat in _UNQUOTED_COL_PATTERNS:
        for m in pat.finditer(cleaned_text):
            raw = _normalize_entity_token(m.group(1))
            if not raw:
                continue
            low = raw.lower()
            if (
                low in _UNQUOTED_COL_STOPWORDS
                or low in _SAFE_TERMS
                or low in col_names
                or low in known_entities
                or low.replace("_", " ") in known_entities
            ):
                continue
            if raw not in unknown:
                unknown.append(raw)
    return unknown


def _check_total_or_sum_claims(
    cleaned_text: str,
    col_names: set[str],
    m_nums: dict[str, set[float]],
    c_nums: dict[str, dict[str, set[float]]],
) -> tuple[int, list[str], list[str]]:
    """Reject 'total <col> = N' / 'sum of <col> = N' unless explicitly computed in evidence."""
    checked = 0
    mismatched: list[str] = []
    unknown_cols: list[str] = []
    seen_spans: set[tuple[int, int]] = set()
    for pat in (_TOTAL_OR_SUM_BEFORE_RE, _TOTAL_OR_SUM_AFTER_RE):
        for m in pat.finditer(cleaned_text):
            span = m.span()
            if span in seen_spans:
                continue
            seen_spans.add(span)
            raw_target = _normalize_entity_token(m.group(1))
            raw_num = m.group(2)
            target_low = raw_target.lower()
            if not raw_target or target_low in _COUNT_NOUN_TARGETS:
                continue
            parsed = _parse_num_token(raw_num)
            if parsed is None:
                continue
            val, is_pct = parsed
            if is_pct:
                continue
            if col_names and target_low not in col_names:
                if raw_target not in unknown_cols:
                    unknown_cols.append(raw_target)
            checked += 1
            col_sum_pool = c_nums.get(target_low, {}).get("sum")
            if col_sum_pool is None:
                # Only allow global sum if exactly one column carries a sum metric.
                cols_with_sum = [c for c, d in c_nums.items() if d.get("sum")]
                if len(cols_with_sum) == 1 and cols_with_sum[0] == target_low:
                    col_sum_pool = c_nums[cols_with_sum[0]]["sum"]
            if not col_sum_pool:
                tag = f"unsupported_metric:{target_low}.sum={raw_num}"
                if tag not in mismatched:
                    mismatched.append(tag)
            elif not _value_matches(val, False, col_sum_pool):
                tag = f"{target_low}.sum!={raw_num}"
                if tag not in mismatched:
                    mismatched.append(tag)
    return checked, mismatched, unknown_cols


def _check_bindings(
    cleaned_text: str,
    col_names: set[str],
    m_nums: dict[str, set[float]],
    m_pcts: dict[str, set[float]],
    c_nums: dict[str, dict[str, set[float]]],
    c_pcts: dict[str, dict[str, set[float]]],
) -> tuple[int, list[str]]:
    checked = 0
    mismatched: list[str] = []

    def _canonicalize_label(raw_label: str) -> str | None:
        key = re.sub(r"\s+", " ", raw_label.strip().lower())
        if key in _LABEL_TO_CANONICAL:
            return _LABEL_TO_CANONICAL[key]
        stripped = re.sub(r"^(?:exact|total)\s+", "", key)
        return _LABEL_TO_CANONICAL.get(stripped)

    def _verify_pair(
        subclause: str,
        match_start: int,
        match_end: int,
        canon: str,
        raw_tok: str,
        carried_col: str | None = None,
    ) -> None:
        nonlocal checked
        parsed = _parse_num_token(raw_tok)
        if parsed is None:
            return
        val, is_pct = parsed
        bound_col, ambiguous = _find_local_column(subclause, match_start, match_end, col_names)
        if bound_col is None and not ambiguous and carried_col is not None:
            bound_col = carried_col
        if ambiguous and canon in _COLUMN_SCOPED_METRICS:
            checked += 1
            tag = f"ambiguous_column_binding:{canon}={raw_tok}"
            if tag not in mismatched:
                mismatched.append(tag)
            return

        pool: set[float] | None = None
        scope = canon
        if bound_col is not None:
            col_pool = (c_pcts if is_pct else c_nums).get(bound_col, {}).get(canon)
            if col_pool:
                pool = col_pool
                scope = f"{bound_col}.{canon}"
            elif canon in _COLUMN_SCOPED_METRICS:
                # Column was explicitly named for a column-scoped metric missing on that column.
                checked += 1
                tag = f"unsupported_metric:{bound_col}.{canon}={raw_tok}"
                if tag not in mismatched:
                    mismatched.append(tag)
                return
        if pool is None:
            pool = (m_pcts if is_pct else m_nums).get(canon)
        # Fail closed when a recognized metric is asserted numerically with NO evidence backing.
        if not pool:
            checked += 1
            tag = f"unsupported_metric:{scope}={raw_tok}"
            if tag not in mismatched:
                mismatched.append(tag)
            return
        checked += 1
        if not _value_matches(val, is_pct, pool):
            tag = f"{scope}!={raw_tok}"
            if tag not in mismatched:
                mismatched.append(tag)

    for clause in _CLAUSE_SPLIT_RE.split(cleaned_text):
        clause = clause.strip()
        if not clause:
            continue
        # Split into sub-clauses so two column metrics in the SAME sentence never cross-bind.
        # Carry forward only a pure topic intro like "For Revenue, mean is 180.0".
        carried_col: str | None = None
        for subclause in _SUBCLAUSE_SPLIT_RE.split(clause):
            subclause = subclause.strip()
            if not subclause:
                continue
            tm = _TOPIC_INTRO_RE.match(subclause)
            if tm:
                cand = _normalize_entity_token(tm.group(1)).lower()
                carried_col = cand if cand in col_names else None
                continue
            local_any, _ = _find_local_column(subclause, 0, 0, col_names)
            active_carried = None if local_any is not None else carried_col
            for m in _LABEL_THEN_NUM_RE.finditer(subclause):
                canon = _canonicalize_label(m.group(1))
                if canon:
                    _verify_pair(subclause, m.start(), m.end(), canon, m.group(2), active_carried)
            for m in _CONCISE_STAT_RE.finditer(subclause):
                canon = _canonicalize_label(m.group(1))
                if canon:
                    _verify_pair(subclause, m.start(), m.end(), canon, m.group(2), active_carried)
            for m in _NUM_THEN_LABEL_RE.finditer(subclause):
                canon = _canonicalize_label(m.group(2))
                if canon:
                    _verify_pair(subclause, m.start(), m.end(), canon, m.group(1), active_carried)
            for m in _NUM_PCT_METRIC_RE.finditer(subclause):
                canon = _canonicalize_label(m.group(2))
                if canon:
                    _verify_pair(subclause, m.start(), m.end(), canon, m.group(1), active_carried)
            if local_any is not None:
                carried_col = None

    return checked, mismatched


def verify_response(
    text: str,
    evidence: dict[str, Any],
    *,
    known_columns: set[str] | None = None,
    allowed_numbers: set[float] | None = None,
) -> VerificationResult:
    """Verify claims, signs, versions, bindings, entities and conclusions against evidence."""
    if not isinstance(text, str) or not text.strip():
        return VerificationResult(
            verified=False,
            checked_numbers=0,
            unsupported_numbers=[],
            unsupported_entities=[],
            reason="Empty response cannot be verified",
        )

    normalized = _normalize_text(text)
    mismatched_bindings: list[str] = []
    checked_bindings = 0

    # 1. Exact dataset version check before stripping version tags.
    expected_version = _extract_dataset_version(evidence)
    if expected_version is not None:
        for vm in _VERSION_EXTRACT_RE.finditer(normalized):
            checked_bindings += 1
            claimed_ver = int(vm.group(1))
            if claimed_ver != expected_version:
                tag = f"dataset_version!=v{claimed_ver}"
                if tag not in mismatched_bindings:
                    mismatched_bindings.append(tag)

    # 2. Separate signed numeric pool vs percentage pool.
    num_allowed: set[float] = set()
    pct_allowed: set[float] = set()
    _collect_evidence_numbers(evidence, num_allowed, pct_allowed)
    if allowed_numbers:
        for num in allowed_numbers:
            if isinstance(num, (int, float)) and not isinstance(num, bool):
                _add_signed_variants(num_allowed, float(num))
                if isinstance(num, float) and 0.0 < abs(num) < 1.0:
                    _add_signed_variants(pct_allowed, num * 100.0)

    known_entities, col_names = _collect_known_entities(evidence, known_columns)
    m_nums, m_pcts, c_nums, c_pcts = _extract_bindings(evidence)
    cleaned = _strip_benign_markers(normalized)

    # 3. Extract & verify every numeric claim against the matching signed pool.
    checked = 0
    unsupported_nums: list[str] = []
    seen_nums: set[str] = set()
    for match in _NUMBER_RE.finditer(cleaned):
        raw_tok = match.group(0)
        parsed = _parse_num_token(raw_tok)
        if parsed is None:
            continue
        val, is_pct = parsed
        checked += 1
        pool = pct_allowed if is_pct else num_allowed
        if not _value_matches(val, is_pct, pool):
            if raw_tok not in seen_nums:
                seen_nums.add(raw_tok)
                unsupported_nums.append(raw_tok)

    # Fail closed if numeric claims exist with no evidence numbers at all.
    if checked > 0 and not num_allowed and not pct_allowed:
        return VerificationResult(
            verified=False,
            checked_numbers=checked,
            unsupported_numbers=unsupported_nums,
            unsupported_entities=[],
            reason="Insufficient evidence to verify numeric claims",
            checked_bindings=checked_bindings,
            mismatched_bindings=mismatched_bindings,
            contradictions=[],
        )

    # 4. Per-metric and per-column sub-clause bindings + unsupported total/sum claims.
    bind_checked, bind_bad = _check_bindings(
        cleaned, col_names, m_nums, m_pcts, c_nums, c_pcts
    )
    checked_bindings += bind_checked
    for item in bind_bad:
        if item not in mismatched_bindings:
            mismatched_bindings.append(item)

    sum_checked, sum_bad, sum_unknown_cols = _check_total_or_sum_claims(
        cleaned, col_names, m_nums, c_nums
    )
    checked_bindings += sum_checked
    for item in sum_bad:
        if item not in mismatched_bindings:
            mismatched_bindings.append(item)

    # 5. Quoted/backticked entity verification + unknown unquoted column verification.
    unsupported_ents: list[str] = []
    seen_ents: set[str] = set()
    if known_entities:
        for pat in (_QUOTED_ENTITY_RE, _BACKTICK_ENTITY_RE):
            for match in pat.finditer(normalized):
                ent = _normalize_entity_token(match.group(1))
                if not _looks_like_entity(ent):
                    continue
                low = ent.lower()
                if low in _SAFE_TERMS or low in known_entities:
                    continue
                if ent not in seen_ents:
                    seen_ents.add(ent)
                    unsupported_ents.append(ent)

    for raw_col in _check_unquoted_columns(cleaned, col_names, known_entities) + sum_unknown_cols:
        if raw_col not in seen_ents:
            seen_ents.add(raw_col)
            unsupported_ents.append(raw_col)

    # 6. Qualitative conclusion reversals, fabricated currency units & unsupported overclaims.
    contradictions = _check_qualitative(normalized, evidence, m_nums, c_nums)
    for curr_issue in _check_currency_units(normalized, evidence, m_nums):
        if curr_issue not in contradictions:
            contradictions.append(curr_issue)

    # 7. BR1 fail-closed typed factual assertions (number-free units, content/PII,
    # provenance, scope, and ungrounded column semantics).
    unsupported_assertions = _check_unsupported_factual_assertions(
        normalized, evidence, col_names, known_entities
    )

    if unsupported_nums or unsupported_ents or mismatched_bindings or contradictions or unsupported_assertions:
        parts = []
        if unsupported_nums:
            parts.append(f"unsupported numbers: {', '.join(unsupported_nums[:6])}")
        if unsupported_ents:
            parts.append(f"unknown entities: {', '.join(unsupported_ents[:6])}")
        if mismatched_bindings:
            parts.append(f"mismatched bindings: {', '.join(mismatched_bindings[:6])}")
        if contradictions:
            parts.append(f"contradictions/overclaims: {', '.join(contradictions[:6])}")
        if unsupported_assertions:
            parts.append(f"unsupported assertions: {', '.join(unsupported_assertions[:6])}")
        return VerificationResult(
            verified=False,
            checked_numbers=checked,
            unsupported_numbers=unsupported_nums,
            unsupported_entities=unsupported_ents,
            reason="; ".join(parts),
            checked_bindings=checked_bindings,
            mismatched_bindings=mismatched_bindings,
            contradictions=contradictions,
            grounding_status="rejected",
            grounding_scope="bounded_evidence_fact_check",
            typed_facts_matched=0,
            unsupported_assertions=unsupported_assertions,
        )

    lower_norm = normalized.lower()
    mentions_col = any(
        re.search(rf"(?<![A-Za-z0-9_]){re.escape(col)}(?![A-Za-z0-9_])", lower_norm)
        for col in col_names
    )
    has_fact_match = (checked > 0) or (checked_bindings > 0) or mentions_col
    return VerificationResult(
        verified=True,
        checked_numbers=checked,
        unsupported_numbers=[],
        unsupported_entities=[],
        reason=None,
        checked_bindings=checked_bindings,
        mismatched_bindings=[],
        contradictions=[],
        grounding_status="verified_facts" if has_fact_match else "advisory_only",
        grounding_scope="bounded_evidence_fact_check",
        typed_facts_matched=max(checked, checked_bindings, 1 if mentions_col else 0),
        unsupported_assertions=[],
    )
