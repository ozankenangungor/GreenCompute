# GreenCompute

A deadline-constrained carbon-aware workload scheduler developed for SENG 491 (Graduation Project I), Ankara Science University, Team 47.

GreenCompute investigates whether flexible computing jobs can be moved to periods of lower electricity carbon intensity without missing their deadlines. The GP1 deliverable consists of the requirements and system design, a local validation prototype, and reproducible retrospective experiments.

**[Software Requirements Specification — Version 3 (corrected public copy)](docs/GreenCompute_SENG491_Team47_SRS.pdf)**

The SRS covers both regions, the ML forecasting design, requirements, architecture and validation evidence. Student ID numbers are omitted from this public copy; the official submission copy retains them.

## What it does

- Loads bundled Great Britain profiles from NESO and optionally authenticated Türkiye profiles from Electricity Maps.
- Compares FIFO, earliest-deadline-first (EDF) and a carbon-aware scheduling heuristic within a 24-hour horizon.
- Uses separate offline histogram gradient boosting models for each region; compares archived predictions with daily and weekly persistence.
- Visualizes task schedules, estimated emissions, modeled active energy and waiting times.

The scheduler simulates one worker with 48 half-hour slots. Türkiye source observations and ML forecasts are hourly and held over two consecutive slots, not treated as independent half-hour measurements. No physical servers are controlled, and no actual carbon savings are measured.

## GP1 results

| Held-out forecast scheduling replay (1 November–11 December 2026) | Great Britain | Türkiye |
| --- | ---: | ---: |
| Historical source observations (1 January–11 December) | 16 560 (half-hourly) | 8 280 (hourly) |
| Workload scenarios | 369 | 369 |
| Policy runs | 2 214 | 2 214 |
| ML-guided estimated emission reduction vs EDF | 1,12% | 1,13% |
| ML-guided missed deadlines | 0 | 0 |

In Türkiye, the ML forecast reduced full-day test MAE by 34,3% relative to daily persistence; in GB, daily persistence achieved lower full-day test MAE. ML-guided scheduling increased average waiting time and did not improve every scenario. The separate 270-scenario GB historical replay achieved a 3,05% reduction versus EDF when the full daily carbon profile was known; this is not an ML result.

The estimates are retrospective and not guaranteed savings. GB reports gCO₂/kWh and Türkiye reports gCO₂eq/kWh; compare policy reductions within regions, not absolute totals between regions.

## Getting started

Requirements: stable Rust, Node.js 24 (LTS), npm and Python 3.12 for model reproduction.

From the repository root:

```bash
(cd frontend && npm ci && npm run build)
(cd backend && cargo run --locked --bin greencompute)
```

Open [http://127.0.0.1:3000](http://127.0.0.1:3000). Select a historical GB profile, load example tasks and run a comparison. The AI Forecast page replays saved forecasts. Bundled GB data and model evidence work offline once dependencies are installed; no Python service or Electricity Maps key is needed for the GB demo.

Türkiye requires approved Electricity Maps academic access and local data collection. See [regional setup, results and license boundaries](docs/REGIONAL_DATA_GP1.md). API keys, licensed raw data, private forecasts and detailed private scheduling archives must stay local; only aggregate research results are reported.

## Project structure

| Directory | Contents |
| --- | --- |
| `backend/` | Rust scheduling algorithms, Axum API, regional data adapters and SQLite |
| `frontend/` | React and TypeScript interface |
| `forecast/` | Reproducible offline forecasting and data collection |
| `data/` | Public GB historical/forecast input data and source attribution |
| `experiments/` | Public GB benchmark and forecast evidence |
| `tests/` | Independent verification, model tests and API/browser smoke tests |
| `docs/` | SRS, diagrams, project plan and validation documentation |

## Tests and reproduction

From the repository root:

```bash
(cd backend && cargo test --locked --all-targets)
(cd frontend && npm ci && npm test && npm run build)
python3 tests/verify_benchmark.py
python3 -m venv .venv
.venv/bin/pip install -r forecast/requirements.txt
.venv/bin/python tests/test_forecast_model.py
.venv/bin/python forecast/train.py --out /tmp/greencompute-reproduced.json
.venv/bin/python tests/compare_model_reproduction.py /tmp/greencompute-reproduced.json
(cd backend && cargo run --locked --bin forecast_benchmark > /tmp/greencompute-forecast-scheduling.json)
python3 tests/verify_forecast.py --scheduling /tmp/greencompute-forecast-scheduling.json
```

GitHub Actions runs the backend, frontend, model and independent replay checks without licensed inputs. For optional authenticated Türkiye verification, follow the regional guide. See [GB AI methodology](docs/AI_FORECAST_GP1.md), [dataset attribution](data/forecast/README.md), [original benchmark validation](docs/VALIDATION.md) and [project plan](docs/PROJECT_PLAN.md).

## Team 47

- Ozan Kenan Güngör — Backend and scheduling
- İrem Akay — Frontend and interface
- Ratib Ayman Ratib Mosleh — Carbon data and evaluation
- Doruk Efe Tanrıverdi — Requirements and quality assurance

Advisor: Dr. Mesut Ünlü.
