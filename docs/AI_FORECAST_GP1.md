# GP1 AI forecast extension — design and evaluation

Team 47 · SENG 491 · Ankara Science University · Dr. Mesut Ünlü · 22 December 2026

This describes the public GB forecasting experiment now incorporated into [SRS Version 3](GreenCompute_SENG491_Team47_SRS.pdf). The original November historical replay remains a separate baseline. For the independently trained Türkiye model and regional validation, see [REGIONAL_DATA_GP1.md](REGIONAL_DATA_GP1.md). It is an offline, retrospective experiment, not GP2 production deployment, live model inference or physical workload control.

## Design

The original Rust scheduler remains the deterministic deadline-constrained decision layer. Python trains a histogram gradient boosting regressor on past national Great Britain carbon-intensity estimates. At each UTC midnight, it predicts 48 half-hour intensities using only archived observations preceding a 30-minute availability buffer. The same fixed model generates each day's predictions in the held-out interval, using newly preceding archived estimates as inputs. The Rust web server reads the generated archive; its API exposes the test forecast profiles, accuracy metrics and aggregate scheduling evidence. React allows selecting a day and method, inspecting the predictions against later estimates, and sending **only the forecast profile** to the existing comparison endpoint. No user-supplied code runs on the backend. The original historical and external NESO forecast modes remain available. A Python environment is needed only to regenerate the model outputs, not to run the web application.

## Requirements and acceptance evidence

| ID | Requirement | Verification |
| --- | --- | --- |
| FR-09 | Generate 48 integer non-negative half-hour values per UTC forecast day from past data with explicit cutoff. | Feature availability tests, archived profiles, Rust archive validation. |
| FR-10 | Report MAE and RMSE of daily naive, weekly naive and ML, on chronologically separate validation and held-out dates. | Independent metric audit and model reproduction. |
| FR-11 | Allow selection of archived forecast day and method, showing source and comparison with later estimates; pass only the selected predictions to the scheduler. | Forecast API and browser smoke, frontend model tests. |
| FR-12 | Evaluate FIFO, EDF, forecast-driven CA and hindsight comparator on identical feasible synthetic workloads, scoring with later actual estimates. | Rust forecast benchmark, independent placements and metric audit. |
| NFR-10 | Preserve archived data provenance, chronology, model parameters, versions and separate train/validation/test partitions; rerun from pinned dependencies. | Data hash/chronology checks, exact local reproduction, CI. |
| NFR-11 | Label archived ML inputs and retrospective results explicitly; report increases as well as decreases, and retain deadline feasibility. | API format, UI labels, independent metric and feasibility checks. |

These identifiers extend the original FR-01–08 and NFR-01–09. In the existing architecture, add an offline forecast training component feeding the archived profile reader. The old scheduler still accepts 48 intensities and does not need a separate ML runtime. The new endpoint is GET /api/ml-forecast; POST /api/compare retains its contract. New profile kinds are archived_ml_forecast, archived_daily_naive_forecast and archived_weekly_naive_forecast.

## Data and methodology

- Source: NESO Carbon Intensity API, GB national actual estimates, CC BY 4.0. Data archives: data/forecast/manifest.json and compressed original JSON responses.
- 16,560 consecutive 30-minute observations from 1 January–11 December 2026 (345 complete UTC days). Retrieval stopped before 12 December because the wider request had missing actual values on 12–13 December. No imputation. See data/forecast/README.md.
- First 8 days are warm-up. Train through 30 September (12,720 labelled rows); validate on 1–31 October (1,488 forecasts); refit fixed model through 31 October (14,208 labelled rows); test on 1 November–11 December (1,968 forecasts over 41 days). Model parameters fixed; test values never used for fit or tuning.
- Inputs: forecast horizon, cyclic hour/day/month, same-clock recent historical intensity, prior-day fallback, two-day and seven-day lags, available prior-week same-slot mean, last-known intensity and rolling historical statistics. The input window ends before the withheld interval ending at forecast origin. Target labels are subsequent estimates. No future actuals are passed to the learner at prediction time. Model: HistGradientBoostingRegressor, 180 iterations, learning rate .06, max 15 leaves, min 25 samples/leaf, L2 2.0, fixed seed 47, early stopping disabled. Predictions rounded and bounded to scheduler-compatible integers. Python 3.12; scikit-learn 1.8.0; numpy 2.3.5; pinned requirements.
- Baselines: same-clock previous-day value (last unavailable slot falls back to two days earlier), same-clock previous-week value. No as-issued forecasts or future generation mix used.
- A separate Rust evaluation plans 3 loads (25%, 50%, 75%) × 3 seeds (101, 202, 303) × 41 days = 369 scenarios. Compare six policies: FIFO, EDF, CA-daily, CA-weekly, CA-ML, CA-hindsight. The last sees the whole actual-estimate profile as a retrospective comparator; it is a heuristic, not a global optimum. All placements are scored on later actual estimates using the original active-energy model; 2,214 total runs. Each scenario uses identical tasks across policies.

## Forecast accuracy (gCO2/kWh)

| Method | October validation MAE | Test MAE | Test RMSE | Test MAE, first 6 h |
| --- | ---: | ---: | ---: | ---: |
| Daily naive | 41.24 | 35.87 | 48.77 | 40.23 |
| Weekly naive | 57.89 | 73.59 | 86.18 | 91.28 |
| Gradient boosting | 28.02 | 41.31 | 51.72 | 26.73 |

ML has lower validation MAE and first-six-hour test MAE than daily naive, but higher overall 24-hour test MAE and RMSE. We retain this result and do not tune on the held-out dates.

## Scheduling results (all 369 scenarios)

| Policy | Post-hoc estimated CO2 (g) | Reduction vs EDF | Mean wait (min) | Deadline misses |
| --- | ---: | ---: | ---: | ---: |
| FIFO | 123,934.0750 | -0.70% | 323.43 | 328 |
| EDF | 123,068.6875 | 0.00% | 335.22 | 0 |
| CA daily naive | 122,680.2250 | 0.32% | 456.07 | 0 |
| CA weekly naive | 123,817.4000 | -0.61% | 455.72 | 0 |
| CA ML | 121,688.2375 | 1.12% | 513.69 | 0 |
| CA hindsight | 119,258.2500 | 3.10% | 453.48 | 0 |

The ML-based method reduces aggregate estimated emissions by 1,380.45 g versus EDF (1.12169%) and by about 0.81% versus daily-naive CA, while keeping deadlines. ML improved 218 scenarios relative to EDF, tied 22, and worsened 129. The ML policy increased mean start wait and cannot guarantee carbon improvement on every day. All policies use the same 720.0625 kWh modeled active energy. The original November-only hindsight reduction (3.05%) is not an ML result. ML reductions against EDF in November and 1–11 December are respectively 1.08% and 1.22%.

Lower forecast MAE and lower scheduling emissions measure different objectives; lower error need not translate to better placements. Our findings are limited to this dataset and task generator. Actual estimates are not direct physical measurements; archive revision/publication timing is not available. Forecast uncertainty, generation mix, idle power, cooling, marginal grid effects and production scheduling are outside the experiment. Negative reductions are possible.

## Reproduction and evidence

From the repository root:

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r forecast/requirements.txt
.venv/bin/python tests/test_forecast_model.py
.venv/bin/python forecast/train.py --out /tmp/greencompute-reproduced.json
.venv/bin/python tests/compare_model_reproduction.py /tmp/greencompute-reproduced.json
(cd backend && cargo test --locked --all-targets)
(cd backend && cargo run --locked --bin forecast_benchmark > /tmp/greencompute-schedule-reproduced.json)
python3 tests/verify_forecast.py --scheduling /tmp/greencompute-schedule-reproduced.json
python3 tests/verify_benchmark.py
(cd frontend && npm ci && npm test && npm run build)
```

Archived evidence: experiments/forecast/forecast_results.json and scheduling_results.json. Python independently checks the original data hashes, date/slot continuity, baseline predictions, error metrics, exact reconstructed schedules and post-hoc scores. The original 810-run audit remains separate. Avoid replacing the evidentiary archive when reproducing.

## References

- NESO, Carbon Intensity API and methodology: https://carbonintensity.org.uk/ and https://api.carbonintensity.org.uk/ (CC BY 4.0).
- Scikit-learn, HistGradientBoostingRegressor: https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.HistGradientBoostingRegressor.html
- Scikit-learn, Lagged features for time series forecasting: https://scikit-learn.org/stable/auto_examples/applications/plot_time_series_lagged_features.html
- [GreenCompute SRS Version 3](GreenCompute_SENG491_Team47_SRS.pdf), especially Sections 1, 4–6, 9–11, and its literature references.
