# GreenCompute — GP1 technical specification

## Research question
For feasible non-preemptive workloads ready at the same time, does a deadline-preserving carbon-aware local search reduce the modeled electricity-generation CO2 relative to chronological EDF, and how does the difference change with worker utilization and waiting time?

## Assumptions and constraints
One simulated worker; 48 slots of half an hour; one contiguous placement per task; all ready at slot 0; completion at or before exclusive deadline boundary; 1–5000 W constant active power; capacity 48 slots. No real server actuation, idle overhead, cooling, lifecycle emissions, spatial scheduling or claim about Türkiye. No paid API, cloud service, authentication or multiuser features are necessary for the local prototype.

## Algorithms and invariant
The earliest-due-date rule is feasible if any schedule can meet all deadlines for this all-ready model. Removing idle time cannot worsen completion times; swapping adjacent reversed deadlines cannot increase maximum lateness. The carbon-aware algorithm starts with this feasible plan. For each task in reverse EDF order, temporarily free its current slots and scan every contiguous free interval ending at or before its deadline. Commit only a lower exact cost (earliest start tie); restore the old placement otherwise. Stop after no moves or at most five passes. Every committed move preserves nonoverlap, duration and deadline. Since other placements do not change, the sum of modeled emissions cannot increase under the same profile. No global optimality claim. FIFO is descriptive because it may miss deadlines.

## Model
For task power P, intensity I per slot, the exact cost numerator is sum(P × I). 30-minute grid: grams CO2 = numerator/2000. Workload energy kWh = sum(P × duration_slots)/2000. Metrics: all task CO2, energy, misses, on-time rate, mean waiting from horizon start, planning microseconds. Percentage reduction = 100 × (EDF-cost − CA-cost)/EDF-cost; undefined for zero baseline.

## Architecture
Rust core library separates validated domain, carbon provider and experiment from Axum application. SQLite stores task definitions, while comparison results are returned to React. The benchmark produces JSON; the UI exports experiment JSON. Historical data is validated and bundled at compile time. Forecast is fetched by a fixed upstream endpoint using verified TLS roots; incomplete data is rejected. Frontend has Overview, Tasks, Scheduler and Experiments. Localhost is the default binding. No remote execution endpoint.

## Requirements and traceability
FR-01: Retrieve and validate 48 half-hour carbon intensities (carbon::historical, carbon::forecast).
FR-02: Create, list, edit, delete local tasks (Axum /api/tasks, SQLite checks).
FR-03: Validate duration/deadline/power and total capacity (scheduler::validate).
FR-04: Compare FIFO, EDF and carbon-aware; reject infeasible instance (scheduler::compare).
FR-05: Compute energy, emissions, wait and misses (scheduler::make_plan).
FR-06: Display carbon graph, comparison, timeline (React).
FR-07: Reproduce and export historical 270 scenarios (experiment::run).
FR-08: Reject invalid or incomplete data and offer explicit historical mode (API and UI).
NFR-01: local, offline historical demonstration after dependencies installed.
NFR-02: identical inputs yield deterministic plans; timing excluded.
NFR-03: no overlap, no lost tasks, no late CA tasks in feasible instances.
NFR-04: transparency: label historical and forecast values; reject missing slots with clear errors and no artificial zero values.
NFR-05: 48 tasks maximum; target comparison latency under 2 seconds locally, not an SLA.
NFR-06: maintainability: separate pure scheduling/data code from the web layer; verify through the source module structure.
NFR-07: keyboard-accessible native form controls, readable responsive layout.

## Prospective GP2 work
Add independently collected timestamped forecast snapshots, compare planned versus subsequently available actual estimates, test prediction error, support a safe fixed local task runner, and extend to release times or more workers if advisor approves. Revisit constraints before claiming external validity.

## Design and project management
See design/ for editable diagram source and PNG exports. Only task definitions are persisted; profiles and comparisons are in-memory values. See PROJECT_PLAN.md for proposed WBS, milestones, GP2 timeline and risks; TEAM_LOG.md for meeting and contribution records. Refer to GreenCompute_SENG491_Team47_SRS.pdf for the submitted review document.
