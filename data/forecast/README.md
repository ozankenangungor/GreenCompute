# Forecast dataset (GP1 extension)

Source: National Energy System Operator (NESO), Great Britain national **estimated historical carbon intensity**, CC BY 4.0. API: https://api.carbonintensity.org.uk/ ; methodology: https://carbonintensity.org.uk/ ; license: https://creativecommons.org/licenses/by/4.0/.

The 12 losslessly compressed raw response bodies and `manifest.json` preserve original timestamps, URL, observation count and SHA-256 of each uncompressed response. Downloaded 22 December 2026 (UTC). The dataset contains exactly 16,560 consecutive non-null 30-minute actual estimates from 1 January through 11 December 2026 inclusive (345 UTC days). Only the `actual` field is used as model ground truth; NESO forecast fields are retained for provenance but not used.

The first attempted wider retrieval returned an incomplete tail at 21 December and missing actual values on 12–13 December. We ended the contiguous experiment at the first incomplete UTC day (12 December exclusive); no missing value was imputed and dates were chosen by availability before training. The separate original November replay remains untouched.

No historical publication timestamps are archived. We withhold the last interval ending at the forecast origin (30-minute buffer), but cannot prove when old actual estimates first became available. This is retrospective forecast simulation, not a prospective or live forecast. The data concern Great Britain, not Türkiye.

To reproduce, use archived files; re-fetching may return revised historical values. `forecast/fetch_history.py` validates full coverage before writing a manifest. Do not overwrite this evidence when reproducing; use `--out` with a new directory.
