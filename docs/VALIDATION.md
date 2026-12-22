# Verification record

Local verification performed on 21 December 2026:

| Check | Observed result |
|---|---|
| Rust automated tests | 22 passed (19 integration and 3 parser tests) |
| Frontend tests | 6 passed |
| Frontend production build | Successful |
| Local API/static serving | 11 smoke checks passed |
| Browser smoke | Demo reset, adding/editing/deleting tasks, comparing algorithms, switching timeline, experiments and mobile-width checks passed; no JS exceptions |
| Historical archive | 1,440 half-hour records, 30 UTC days |
| Benchmark | 270 scenarios, 810 algorithm runs, 2,460 tasks per algorithm |
| CA feasibility | No misses; strict improvement relative to EDF in 220 scenarios, ties in 50 |
| FIFO feasibility | 240 missed modeled task deadlines |
| Live forecast | Unavailable/incomplete during test; explicit HTTP 502 and clear historical fallback instruction verified |
| CI workflow | Included; refer to GitHub Actions for subsequent runs |

The bundled JSON is a real completed local benchmark. Historical replay deliberately uses full daily actual-estimate profiles, not timestamped prospective forecasts. Synthetic task duration, power and deadline values are model inputs. Estimates omit idle electricity, cooling, embodied emissions and grid marginal effects, and cannot establish real-world avoided carbon. The interface simulates task placement rather than executing physical tasks.

Backend and frontend locks are provided for installation. Build the frontend with the npm commands in README.md before running the application from a fresh clone. No private database, runtime credentials or node_modules/target directories are included.

Independent audit: `python3 tests/verify_benchmark.py` independently validates the archived SHA-256, UTC slot chronology, the full 270-scenario/810-trial output, placements, metrics, total reduction and feasibility. The audit passed on 21 December 2026. All 810 exported trial metrics and all nine aggregate summaries match independently computed results; the JSON contains metrics rather than placement lists, so the independent placements are checked for feasibility rather than exact equality against JSON placement arrays. The test does not execute the Rust algorithm or contact an external API, and does not provide evidence of measured real-world carbon savings. Run it again after regenerating the benchmark.

Local API latency check (21 December 2026): `python3 tests/performance_smoke.py http://127.0.0.1:3000`. The debug server handled 30 requests for each of 24 and 48 one-slot tasks on the 30 historical profiles, after three warm-up calls per size. The 24-task median/p95/max were 1.646/2.863/4.372 ms; the 48-task values were 2.488/5.969/7.576 ms. All 60 requests met the 2-second target. The raw timing observations are in `experiments/local_api_latency.json`. This is a development-machine loopback HTTP and JSON parsing test, not a production SLA, browser render measurement or live forecast test. Timings will vary by machine.

## GP1 AI extension — validation, 22 December 2026

- Rust: 25 tests passed; frontend: 9 tests passed; Python: 5 forecast model tests passed.
- Independent original benchmark: 810 runs, 9 summaries passed.
- Independent AI benchmark: 2,214 runs, 72 summaries passed.
- Duplicate training on a separate machine: all 3,456 validation and test predictions reproduced exactly.
- Legacy HTTP smoke (11 checks), live NESO profile (48 slots), archive API smoke and headless browser desktop/mobile checks passed.
- Frontend build passed; npm audit reported zero vulnerabilities after the test-tool dependency upgrade.
- The experiment is a retrospective replay with no live ML service and no physical emissions measurements.

See [AI_FORECAST_GP1.md](AI_FORECAST_GP1.md) for the results and limitations.
