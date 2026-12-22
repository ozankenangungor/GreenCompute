# GreenCompute

GreenCompute is our Software Engineering graduation project at Ankara Science University (SENG 491, Team 47). It explores how flexible computing jobs can be scheduled during lower-carbon periods without missing their deadlines.

## What it does

- Loads public Great Britain profiles from NESO and optionally authenticated Türkiye profiles from Electricity Maps.
- Compares archived day-ahead machine learning predictions with daily and weekly persistence in each region.
- Compares FIFO, earliest-deadline-first (EDF), and a carbon-aware scheduling heuristic.
- Visualizes task timelines, estimated CO₂ emissions, energy consumption and waiting times.
- Runs reproducible experiments on historical data.

The prototype simulates a single worker over a 24-hour horizon with 30-minute time slots. It estimates electricity-related emissions rather than controlling physical servers or measuring actual carbon savings.

## Getting started

Requirements: stable Rust, Node.js 24 (LTS), npm and Python 3 for the independent experiment verification.

From the repository root:

```bash
cd frontend
npm ci
npm run build
cd ../backend
cargo run --locked --bin greencompute
```

Open [http://127.0.0.1:3000](http://127.0.0.1:3000). Select a historical profile, load the example tasks and run a comparison. Historical mode works offline after the dependencies are installed.

## Project structure

| Directory | Contents |
| --- | --- |
| `backend/` | Rust scheduling algorithms, Axum API and SQLite integration |
| `frontend/` | React and TypeScript interface |
| `data/` | Historical carbon intensity data and source attribution |
| `experiments/` | Archived benchmark results and latency observations |
| `tests/` | Independent verification and smoke tests |
| `docs/` | SRS, architecture diagrams, project plan and validation record |

## Tests and experiments

From the repository root:

```bash
(cd backend && cargo test --locked --all-targets)
(cd frontend && npm ci && npm test && npm run build)
python3 tests/verify_benchmark.py
```

To regenerate the benchmark:

```bash
(cd backend && cargo run --locked --bin benchmark > ../experiments/results.json)
python3 tests/verify_benchmark.py
```

The original public GB experiment covers 30 historical days (270 scenarios and 810 algorithm runs). The forecast replay evaluates 369 scenarios and 2,214 policy runs per region. See [regional setup and evidence](docs/REGIONAL_DATA_GP1.md) for the authenticated Türkiye workflow and aggregate results. Licensed data and keys stay local. For reproducibility details, see [data/README.md](data/README.md) and [docs/VALIDATION.md](docs/VALIDATION.md).

## Team 47

- Ozan Kenan Güngör — Backend and scheduling
- İrem Akay — Frontend and interface
- Ratib Ayman Ratib Mosleh — Carbon data and evaluation
- Doruk Efe Tanrıverdi — Requirements and quality assurance

Advisor: Dr. Mesut Ünlü.

The repository contains the GP1 prototype, the [original SRS](docs/GreenCompute_SENG491_Team47_SRS.pdf), and regional design and validation notes. The project plan and next-phase work are in [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md).

## AI forecasting extension (GP1)

The experimental forecast module learns from historical carbon-intensity estimates and predicts the 48 half-hour slots of the next day. The dashboard replays saved forecasts, so it works offline without a Python service. It is not a live forecasting service.

- [Method, requirements and results](docs/AI_FORECAST_GP1.md)
- [Dataset and attribution](data/forecast/README.md)
- [Forecast and scheduling experiment](experiments/forecast/)

Run the independent checks from the repository root:

```bash
python3 -m venv .venv
.venv/bin/pip install -r forecast/requirements.txt
.venv/bin/python tests/test_forecast_model.py
.venv/bin/python forecast/train.py --out /tmp/greencompute-reproduced.json
.venv/bin/python tests/compare_model_reproduction.py /tmp/greencompute-reproduced.json
(cd backend && cargo run --locked --bin forecast_benchmark > /tmp/greencompute-forecast-scheduling.json)
python3 tests/verify_forecast.py --scheduling /tmp/greencompute-forecast-scheduling.json
```

On the held-out replay (1 November–11 December 2026), ML reduced the scheduler's aggregate estimated CO₂e by 1.12% against EDF, with zero deadline misses. The daily persistence forecast had lower overall MAE than ML. These are retrospective estimates, not measured emissions or guaranteed savings. The submitted GP1 SRS remains unchanged; the extension is documented separately for advisor review.

## Optional Türkiye data and regional forecasting

Great Britain remains the bundled, verified offline GP1 study. Türkiye requires approved Electricity Maps academic access. See [Regional data setup, experiment and license boundaries](docs/REGIONAL_DATA_GP1.md). No Turkish measurements or model results are bundled.
