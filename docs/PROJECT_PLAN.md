# GreenCompute project plan — proposed, advisor review

## GP1 closure
The preliminary prototype and initial report already exist. The following are **remaining work**, not claims of completed student activities. SENG 491 Team 47 has four registered members. The SRS is due 14 January 2027 at 23:59 according to the graduation project system. Proposed dates: 21–24 Dec scope and roles; 25–31 Dec requirements review and reproduction; 1–7 Jan revisions and preparation; 8–13 Jan rehearsal and final checks. GP2 dates are relative, not an official calendar.

| ID | Work package | Proposed responsible role | Completion evidence | Status |
|---|---|---|---|---|
| GP1.1 | Confirm project scope, title, team and advisor | All members | Recorded actual advisor decision and roster | Open |
| GP1.2 | Review problem, literature, SRS, diagrams and trade-offs | All members | Agreed requirements and design baseline | Draft supplied; team review open |
| GP1.3 | Reproduce the application, data and experiment locally | Backend + evaluation roles | Test output, data digest, 810-trial independent check | Prototype verified in development environment; student rerun open |
| GP1.4 | Complete learning and contribution records | Each member | Dated, truthful individual records | Open |
| GP1.5 | Prepare presentation and submit required approved files | All members | Rehearsal; advisor's format/deadline confirmed | Draft materials supplied; formal delivery open |

## Proposed GP2 (relative weeks, not a university calendar)
Week 1 begins after GP1 scope approval and the GP2 start date. Roles are placeholders for actual assignment. Tasks may overlap. The local historical simulation is the fallback if live forecasts or hardware measurements cannot be validated.

| ID | Package | Weeks | Dependencies | Role | Exit criterion |
|---|---|---|---|---|---|
| WP1 | GP1 review, scope freeze and test baseline | 1–2 | GP1 approval | All | Accepted scope, versioned backlog, rerun tests |
| WP2 | Timestamped forecast capture and archive | 2–4 | WP1 scope | Data/evaluation | Valid UTC slots, issue time, retrieval time, actual data matched later; missing data reported |
| WP3 | Forecast-aware replay and comparative evaluation | 4–6 | WP2 usable samples | Backend + data | Compare forecast-driven schedule against later actual estimates; no future-data leakage |
| WP4 | Safe allow-listed local task runner (if approved) | 5–8 | WP1; separate execution design | Backend | Run only approved fixed test tasks; log start/end and failure; never run arbitrary user commands |
| WP5 | Interface integration and demo | 7–9 | WP3 and WP4 where approved | Frontend | Show source, planned/actual status and clear error paths |
| WP6 | Validation, limitations and final report | 9–11 | WP3, WP5 | All | Repeatable test record, report, data provenance, honest limitations |
| WP7 | Rehearsal, presentation and submission | 12 | WP6 | All | Working offline fallback, individual explanations and required files |

Milestones: M1 end of W2 (scope); M2 end of W4 (data capture); M3 end of W6 (prospective evaluation); M4 end of W9 (integrated demo if approved); M5 end of W12 (submission). Direct energy measurement is optional and depends on an approved, available measurement method. No purchase, paid cloud, distributed server control, or guaranteed carbon reduction is a dependency.

## Risks
Likelihood and impact are qualitative planning estimates (L/M/H). Review at real meetings; do not claim they are measured probabilities.

| ID | Risk | Likelihood / Impact | Mitigation | Contingency |
|---|---|---|---|---|
| R1 | Advisor asks for different scope or title | M/H | Confirm scope before further development | Revise only the required work packages |
| R2 | Future NESO API unavailable or incomplete | H/M | Archive valid snapshots; reject missing slots; timeouts | Offline historical replay; do not claim prospective result |
| R3 | Forecast error changes carbon ranking | H/H | Freeze forecasts before actual data is known; compare later actual estimates | Report null/negative benefit where observed |
| R4 | Task duration/power differs from model | M/H | Record assumptions and representative measurements when possible | Keep result explicitly modeled |
| R5 | Unsafe or unreliable real-task execution | M/H | Allow-list fixed tasks; bounds, timeout, isolation and explicit approval | Do not execute; retain simulation |
| R6 | Infeasible workloads or deadline conflicts | M/M | Validate capacity; require feasible EDF before local search | Report infeasible input, not successful schedule |
| R7 | Team availability, unconfirmed contributions | M/H | Confirm roles, issue-based task records, peer review, weekly brief sync | Reduce scope, notify advisor; never invent work |
| R8 | Setup/demo/network fails | M/M | Pin dependencies, rehearse on presentation computer, bundle historical data | Build frontend before demo; offline historical run; screenshots as secondary evidence |
| R9 | Wrong interpretation of emission estimate | M/H | Distinguish average grid intensity, modeled operational CO₂ and causal savings | Avoid actual emission-reduction claims |
| R10 | Academic format or submission mismatch | M/H | Check current instructor requirements and official template | Correct before submission; do not sign unverified declarations |
