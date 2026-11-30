# Quality gates

A gate passes only with observable artifacts and checks. Apply only gates relevant to the requested scope.

## G0 — rules and inputs

- Current official rules/template source and access date recorded.
- Every supplied problem and attachment inventoried and readable, or the exact unreadable item is blocked.
- Deadline, deliverable formats, anonymity and AI-use requirements recorded without guessing.

## G1 — selection

- All available candidate problems compared on route quality, feasibility, data, validation, time and team fit.
- Primary and fallback selected with evidence, rejection argument and flip condition.

## G2/G3 — problem and model contracts

- Every sub-question maps to a direct output and verification method.
- Symbols, units, constraints and cross-question dependencies are consistent.
- Baseline, main model, rejected alternative, assumptions, solver, validation, refutation and fallback are explicit.
- Inputs and parameters have provenance or are clearly labeled assumptions/scenarios.

## G4/G5 — execution

- Code actually ran against the authoritative inputs.
- Commands, environment, parameters, seed, logs and outputs are recorded.
- Required questions have non-placeholder outputs; NaN/Inf, unit and constraint failures are resolved.
- A successful process exit is not sufficient evidence of model correctness.

## G6 — verification

- Key results are independently recalculated or checked through a materially different path.
- Appropriate baseline, limiting-case, feasibility, residual, holdout, uncertainty, sensitivity, ablation or stress tests were performed.
- Failure boundaries and unsupported claims are reported.

## G7 — figures

- Each figure has a stated claim, real data mapping, units, readable labels and reproducible code.
- Captions explain what is shown and the conclusion; text does not contradict the graphic.
- Vector or high-resolution deliverables and visual inspection exist when required.

## G8 — manuscript

- Abstract answers each question with method, important quantitative result and conclusion.
- Equations define symbols; tables/figures/formulas are numbered and cited consistently.
- All manuscript numbers match authoritative outputs and all citations are traceable.
- Model limits, sensitivity and decision implications are explained.

## G9/G10 — audits and submission

- Relevant specialist audits target the same manuscript version and have no unresolved P0/P1 issue.
- Word/PDF rendering is visually inspected page by page where available.
- Anonymity, metadata, filenames, references, appendices, code/data mappings and AI disclosure comply with verified rules.
- Submission archive/file manifest and SHA-256 hashes match the verified candidate checkpoint.
- The package was built from an explicit allowlist and internal paths, identities, secrets, logs and workflow files are absent.
- Team human review is recorded before any claim beyond local production completion.

If a required runtime or visual check is unavailable, use `BLOCKED` or `NOT_VERIFIED`; list the exact manual check required.
