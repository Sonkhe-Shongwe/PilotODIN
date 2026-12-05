# P4 | IPD-1 first failure cause and bounded correction proposal

5 December 2026. Read-only evidence intake against 13721dc14fca28c8b6837b98e503aaf68d4d9bdb, previous state be55125d242c955f8cae7adfa5b36e4daa39c2bc. [Original terminal failure](./P4_IPD_1_DEMONSTRATION_RESULT_2026-12-05.md) blob 44677c752112540fc44180316bbb27717cf91538; integrated product 2ffb55d74973ba49357744a3fab4c84053622deb, tree f1c55d2b0213e0cf3811d3ff6a2f247748c112b1. Owner returned the existing JUnit failure record; first extraction command failed due to PowerShell/WSL shell quoting, second direct utility read succeeded. Neither extraction ran the product. No private memory addresses or unrelated traceback material retained.

```text
FAILED_TEST=test_integrated_retail_journey
MESSAGE: KeyError: ('outliers', 'Sales')
tests/test_ipd1_retail_journey.py:87
assert issues[("outliers","Sales")]==1
```

The preceding executed assertions confirm generated upload, byte/version identity, 6 rows/4 columns, no applied actions, and one missing value each in Sales and Outcome. No later investigations or report checks reached; no extra progress claimed.

Exact witness `tools/ipd1_retail_journey.py` 720d2f3ebc96cef43a333155f4d43a6be90bd8ab. Independently inspected product `backend/quality.py` blob 9be6bd257d5fa66d2b02a4215d131211320b513b: _outlier_profile returns None when len(finite)<20 or finite.nunique()<6; _issues emits an outlier finding only if a profile exists with outliers. Fixture has five finite observations and five unique Sales values (100,200,300,400,10000), hence Quality correctly suppresses the outlier flag. The first failure is a witness contract mismatch, not evidence of a product defect. Different contract for explicitly requested numeric distribution: `backend/analytics.py` blob 5f06cfff46dc03b8fded76c883ca776e91c550bb computes Tukey fences for nonempty finite observations, and `backend/autonomous_analysis.py` fc57b2c342755143e97a2b3406cd0279f7c77186 routes this step to analytics.investigate. Independent expected Q1=200, Q3=400, upper fence=700; 10000 is the one descriptive IQR outlier. Existing distribution and report expectations of one remain unchanged; this later path was not executed in IPD-1.

## Proposed correction (NOT AUTHORISED OR IMPLEMENTED)

Replace only the erroneous Quality witness assertion with `assert ("outliers","Sales") not in issues`, with an explanatory comment recording the existing threshold. This is an affirmative negative-policy check, not dropping the check or relaxing product policy. Keep six-row fixture, every other analytical fact, all 14 steps, all six exhibits, both immutable revisions and six deliverable hash requirements unchanged. Do not edit Quality or analytics product code or change acceptance. A separate explicit owner decision may authorise one corrected witness and fresh one-use R2 binding with new exclusive scratch paths, source and environment admission, preserved original receipt/marker/JUnit hash and prior DAI evidence, no replay, no additional diagnostics or package acquisition, fail closed. Only necessary runner/worker binding and prior preservation changes for R2; retain original armed files and first failed attempt. No subsequent stage assumed pass. No runtime execution or new product changes here. R0 target, no paid resources requested.

IPD 1/3 unchanged, official 14/20, source 15/17, DAI 3/3 integrated. Original six open official gates, installer/P5/release holds and 87 detached references unchanged. First failure resolved diagnostically, integrated journey remains failed until actual new authorised result.
