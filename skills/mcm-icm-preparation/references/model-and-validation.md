# Modeling routes and validation contracts

These are internal engineering choices, not official award formulas. A–F labels alone do not determine the model. Compare the actual tasks and data across available problems using the existing route-selection specialist.

## Select an executable route

Inventory deliverables, data access/licensing, missing parameters, dominant constraints, team skills, solver/runtime and validation opportunities. Compare a simple baseline, proposed main route and one serious alternative; state a fallback and the evidence that would flip the choice. Avoid subjective weighted scores with fake precision. Prototype the uncertain bottleneck before committing; a route with inaccessible essential data cannot be the sole route.

| Task family | First executable route | Stronger route only if useful | Evidence needed before a strong claim |
|---|---|---|---|
| Mechanism / dynamics | dimensionally consistent balance equation, ODE or low-dimensional PDE | spatial model, coupled fields, moving domain | conservation, boundary conditions, timestep/grid refinement, limiting/analytic case; parameter identifiability distinct from fit |
| Allocation / scheduling | LP/MILP or feasible constructive schedule | robust/scenario optimization, decomposition | independent feasibility/objective audit, solver status and gap, bound certificate or exhaustive small case; state whether optimality is global, bounded or unknown |
| Prediction / data insights | naive/seasonal baseline and simple regression | probabilistic, hierarchical or nonlinear model | time/group appropriate held-out split, train-only preprocessing/tuning, calibration and interval coverage; no future leakage or aggregate-identity leakage |
| Networks / search / policy | graph/path/coverage model with explicit state and costs | adaptive planning or stochastic control | connectivity/coverage/termination evidence, boundary and adversarial cases, multiple seeds with comparable budgets |
| Environment / sustainability | stocks/flows and transparent scenarios | multiobjective/robust system model | units, time horizon, system boundary, tradeoffs, uncertainty, scenario dependence; no double-counting environmental benefits |
| Social / policy / evaluation | mechanism-based indicators plus interpretable baseline | causal analysis only with identification; otherwise scenarios | population/selection bias, missingness, weight/rank sensitivity, costs and affected groups; correlation and subjective scores cannot establish intervention benefits |

## Information and objective audit

For each decision timestamp list available observations, published forecasts, fitted parameters and unknown future values. Freeze the training/validation procedure before testing; tune only on past/training data. Make hindsight/perfect-information results visibly separate from deployable policy. In simulation, compare alternatives on common scenarios/seeds, initial conditions, feasible actions and cost accounting. Report the actual downstream objective as well as prediction errors. Explain a gain through ablation or a matched counterfactual where appropriate, without presenting simulation as real-world causal identification.

## Claim-matched verification

- Numerical accuracy: residual, discretization error, modeling error and parameter uncertainty are different quantities. A stable solver or small residual does not certify the physical model.
- Optimization: for minimization, feasible incumbent is an upper bound and a valid relaxation/proof gives a lower bound; reverse directions for maximization. Record both when available. Time limit with no certificate is `UNKNOWN`, not `INFEASIBLE`. Heuristics require multi-start/stress comparisons, not a global-optimum label.
- Robustness: select perturbations from measurement/parameter uncertainty or meaningful policy scenarios. Report sign/ranking changes and failure thresholds. A universal ±10% ritual is insufficient. Monte Carlo intervals need stated distribution, seed and enough sampling to support the stated precision; use dependence-aware resampling where necessary.
- Coverage/termination: success at sampled grid centers does not certify cells or a continuum. Use a mathematical margin, interval/cell bound or clearly state empirical coverage only. A stopping rule must exclude unresolved states or identify the remaining risk.
- Transfer: evaluate beyond fitted examples (time, group, scale or boundary as appropriate). Avoid cross-validation that leaks repeated entities or neighboring time windows.

## Results and reproducibility

Use a machine-readable result table for manuscript numbers with result ID, value, unit, population/time, denominator, baseline, source input hash, parameter/seed, code command and output hash. Track uncertainty and rounding separately. Recompute key totals, constraints and representative cases with a different calculation path. Store code/data/environment internally even when COMAP accepts only the PDF. If a dependency is absent, first assess SciPy/HiGHS or another available alternative; never claim a solver or environment was installed or run based on its name alone.

The 2026-11-08 environment probe found Python, NumPy, SciPy, pandas, scikit-learn, matplotlib and pdfplumber available; `cvxpy`, `pulp`, PyMuPDF and pypdf were not found. This is availability only, not a solver benchmark or full contest readiness check. Recheck in each actual project.
