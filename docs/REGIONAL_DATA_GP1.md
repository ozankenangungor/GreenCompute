# Regional carbon data extension (GP1)

The bundled NESO Great Britain study remains the validated, offline GP1 baseline. This extension adds a second provider, Electricity Maps Türkiye (`TR`), with authenticated local evidence verified on 22 December 2026. The public GB baseline remains independently reproducible without a key.

## Provider selection and measurement basis

- GB: NESO, 30-minute grid carbon intensity in gCO₂/kWh; existing data, experiments and offline model remain unchanged.
- TR: Electricity Maps v5, hourly **direct consumption-based** greenhouse-gas intensity in gCO₂eq/kWh, accounting for flows as defined by the provider. The two metrics are not identical; compare reductions against EDF within each region, not absolute CO₂/CO₂eq totals between regions.
- Request `resamplingMethod=NONE`, `temporalGranularity=hourly`, `emissionFactorType=direct`, `flowTraced=true`. No missing values are filled. Each valid hourly value is rounded once and held over two 30-minute scheduling slots, not two independent observations. The supplied scheduler and EDF/FIFO/CA algorithms are unchanged.
- UTC date boundaries are used in both grids. Forecast starts at the next complete UTC hour on TR, next half-hour on GB; 24 hours of complete future values are required. Provider-denied, unavailable, partial or invalid data produce explicit errors. GB remains available but is never substituted as TR. For Türkiye, first request a 24-hour provider forecast; request 48 hours only if the complete future 24-hour window is missing.

## Activate access

Go to https://app.electricitymaps.com/ and activate an academic license using a verified university email under Settings → Access. The academic activation screen is https://app.electricitymaps.com/settings/access?license=academic. Confirm Türkiye and the historical/forecast endpoints in https://app.electricitymaps.com/coverage. The terms prohibit redistribution of datasets and API tokens. Keep the backend bound to loopback and do not share raw data or derived data arrays outside the approved license.

Set the API key only locally (Bash; no key in shell history):

```bash
read -rsp 'Electricity Maps API key: ' ELECTRICITY_MAPS_API_KEY; echo
export ELECTRICITY_MAPS_API_KEY
cd backend
cargo run --locked --bin greencompute
```

The frontend never receives the token. It only displays whether the server has a configured key, **not** whether provider access has been verified. In Overview/Scheduler, select Türkiye, a completed UTC day and Load day, or Fetch forecast. If the account lacks forecast coverage, use historical replay only. Existing GB API and experiments continue offline.

After starting the authenticated local backend, run `python3 tests/turkey_live_smoke.py` from the repository root. Use `--date YYYY-MM-DD` for an available completed UTC day; `--require-forecast` makes external forecasting a strict acceptance gate. The test logs status only, not licensed hourly values.

## Reproducible Türkiye experiment (requires approved local access)

Run in the repository root, with the API key exported. Python 3.12 and pinned requirements.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r forecast/requirements.txt
.venv/bin/python forecast/turkey_experiment.py fetch
.venv/bin/python forecast/turkey_experiment.py train
(cd backend && cargo run --locked --bin forecast_benchmark -- --turkey > ../experiments/private/turkey_scheduling.json)
python3 tests/verify_turkey_experiment.py
```

The default UTC data collection period matches the GB experiment (Jan 1 through Dec 11, 2026 inclusive). If provider coverage differs, explicitly choose complete dates via `--start` and `--end-exclusive`; choose fixed chronological splits with `--validation-start` and `--test-start` before inspection of held-out results. Missing data abort; no fabricated figures or post-hoc tuning. The collector stores timestamped raw chunks and a SHA-256 manifest; files and results are restricted to gitignored `data/private/` and `experiments/private/`, and it refuses to overwrite existing evidence. A failed collection may leave an incomplete private directory; preserve or move it before retrying. Do not use `git add -f` for those data.

The Türkiye forecast is a separate hourly histogram-gradient-boosted regression model, not GB weights applied to Türkiye. It uses a one-hour availability buffer, previous-day and weekly persistence comparators, a frozen validation/test split, native hourly MAE and RMSE, then duplicated scheduling vectors for the existing 48-slot experiment. The Rust benchmark evaluates six policies on identical jobs and later actual estimates. The independent standard-library audit verifies raw hashes, exact timestamps, counts, persistence predictions, forecast score, placement and every summary. Only complete matching local forecast and scheduling archives are served to the AI Forecast page. Retrospective actuals are estimates, not as-issued snapshots, and the findings represent modeled electricity-related emissions, not measured avoided carbon.

## Acceptance and test strategy

CI tests the parser with explicitly synthetic examples, invalid zone, units, resolution, absent/duplicate/misaligned values, forecast boundary, native hourly model feature isolation, and pair-preserving expansion. The offline GB reproduction remains the release baseline. The authenticated historical and forecast profiles, comparisons and private ML archive endpoint passed on 22 December. Other accounts still require their own academic access; CI deliberately uses no secret or licensed dataset.

API reference: https://app.electricitymaps.com/docs/reference/sustainability/carbon-intensity/actuals/range ; https://app.electricitymaps.com/docs/reference/sustainability/carbon-intensity/forecasts/latest ; https://app.electricitymaps.com/docs/quickstart/authorization .

Academic usage: https://help.electricitymaps.com/en/articles/13168512-academic-data-access-and-availability .

## Local verification (22 December 2026)

- Public Electricity Maps v5 zones endpoint confirmed Turkey, zone key TR and country code TR. This is not authenticated data access.
- 31 Rust tests, 10 frontend tests, and 12 Python model/feature tests passed.
- Existing 810 historical trials, 2,214 forecast-policy runs and summaries independently reproduced/verified.
- Original, AI and regional browser smoke flows passed, including mobile width and explicit unconfigured-Türkiye state.
- Disposable, clearly synthetic native-hourly pipeline fixture passed training, scheduling and independent audit. No synthetic data or findings were retained in the project.
- Authenticated Türkiye history/forecast access, country-specific model evaluation and scheduling replay were subsequently verified on 22 December; see the aggregate results below. Reproduction requires approved credentials and local archives.

## Verified regional results (22 December 2026)

Source: Electricity Maps Türkiye (TR), direct consumption-based, hourly gCO₂eq/kWh. The private archive contains 8,280 complete hourly observations (1 Jan–11 Dec 2026 UTC; 50 hashed chunks). Held-out test: 1 Nov–11 Dec (984 hourly predictions). Initial training: 6,360 labels; final refit: 7,104 labels. The local deterministic refit reproduced all 1,728 validation/test hourly predictions.

| Method | Validation MAE | Test MAE | Test RMSE |
| --- | ---: | ---: | ---: |
| Daily persistence | 24.03 | 31.54 | 41.35 |
| Weekly persistence | 62.99 | 33.24 | 42.70 |
| Gradient boosting | 21.22 | 20.71 | 27.49 |

MAE/RMSE are in gCO₂eq/kWh. ML test MAE is 34.3% lower than daily persistence. In contrast, GB daily persistence had lower full-day test MAE than GB ML.

| Policy | Estimated gCO₂eq | Reduction vs EDF | Mean wait (min) | Missed deadlines |
| --- | ---: | ---: | ---: | ---: |
| FIFO | 212031.34 | 0.10% | 323.43 | 328 |
| EDF | 212250.30 | 0.00% | 335.22 | 0 |
| CA daily | 210677.49 | 0.74% | 543.15 | 0 |
| CA weekly | 210638.60 | 0.76% | 541.96 | 0 |
| CA ML | 209857.81 | 1.13% | 578.16 | 0 |
| CA hindsight | 205936.74 | 2.97% | 546.26 | 0 |

369 scenarios per policy; 2,214 independent placements/scores and 72 summaries verified. Each policy uses 720.0625 kWh modeled active energy. CA ML improved 237 scenarios, tied 11 and worsened 121. Mean waiting time increased. This is retrospective simulated estimated emissions, not measured abatement. Hindsight is a comparator and not a deployable forecast. Do not compare absolute GB CO₂ and TR CO₂eq totals.

Run the optional additional checks against an authenticated loopback backend and a collected private archive:

```bash
.venv/bin/python tests/reproduce_turkey_model.py
python3 tests/region_live_smoke.py --archive
```

The 31 Rust, 10 frontend and 12 Python tests, original 810-run replay, GB 2,214-run forecast replay and TR 2,214-run replay passed locally. Only aggregates appear here. The private source observations, prediction arrays, and credentials are not distributed.
