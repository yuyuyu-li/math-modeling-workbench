# End-to-end workflow

Use this reference only for a complete project. Each phase produces evidence consumed by the next phase. Keep the authoritative artifact paths in `workflow_control/evidence-ledger.json`.

## Phases

| Phase | Required work | Primary skill | Required evidence | Exit gate |
|---|---|---|---|---|
| F0 Rules and input preflight | Verify current official rules, inventory problem files/attachments, check file readability, record deadline and deliverables | file tools as needed | rule sources, input hashes, attachment inventory, environment constraints | G0 |
| F1 Topic selection | Compare every available problem and at least a minimum/strong route for viable candidates; include team fit and fallback | `$math-modeling-contest-route-selection` | problem cards, route cards, score evidence, flip conditions, selected and fallback problem | G1 |
| F2 Problem contract | Restate deliverables, variables, constraints, units, cross-question dependencies and success metrics | `$建模手`; optionally `$bzd-problem-restatement` | `题目分析报告.md`, `术语表格.md`, task-to-output matrix | G2 |
| F3 Model contract | Define baseline, main model, rejected alternative, assumptions, data/parameter provenance, solver, validation, refutation and fallback | `$建模手`; `$bzd-model-dictionary` for serious candidates | equations/algorithm specification, assumption ledger, model-choice evidence, validation plan | G3 |
| F4 Minimal executable result | Implement the smallest end-to-end calculation for every required question before scaling or polishing | `$编程手` | executable code, environment/seed, small real output, constraint and unit checks | G4 |
| F5 Full computation | Run authoritative data processing, model fitting/optimization/simulation and requested scenarios | `$编程手` | immutable raw inputs, processed data, logs, result tables, run manifest and hashes | G5 |
| F6 Verification and robustness | Independently recalculate key quantities; test constraints, limiting cases, baselines, sensitivity, uncertainty or out-of-sample behavior as appropriate | `$编程手`; `$bzd-model-solution-checker` diagnoses gaps | verification scripts/results, residuals or feasibility checks, robustness evidence, failure boundaries | G6 |
| F7 Figures and narrative evidence | Map each judge-visible claim to a result table or figure; create only figures that advance the argument | `$科研可视化工具`; selectively `$modelviz-skill` | figure contract, reproducible scripts, vector/high-resolution outputs, visual QA | G7 |
| F8 Formal paper | Write from verified evidence, maintain number/formula/figure/citation consistency, then export early | `$论文手`, `$DOCX工具`, optionally `$LaTeX工具` | authoritative source manuscript, editable Word, rendered PDF, citation map | G8 |
| F9 Specialized audits | Run only applicable section and final audits in dependency order; repair root causes and invalidate stale passes | see `audit-routing.md` | version-bound audit reports and repair ledger | G9 |
| F10 Submission package | Inspect rendered pages, anonymity, metadata, filenames, attachments, AI disclosure and archive contents | document/file tools plus final audits | final hashes, package manifest, manual-upload checklist, verified submission candidate checkpoint | G10 |

## Decisions that must be explicit

- why the chosen problem beats the fallback under team/time constraints;
- why the main model beats a simpler baseline and at least one plausible alternative;
- which evidence could refute the route and what happened when it was tested;
- what is empirical, assumed, derived, simulated or externally sourced;
- what the model cannot support;
- which final conclusions answer each original question directly.

## Parallel work

Parallelize only independent read-only research, attachment inspection, prototypes or verification. One controller owns authoritative state, and only the designated writer updates a given production artifact. Merge results only after checking consistent units, definitions, data versions and assumptions.

## Scope discipline

Do not add a model merely to look sophisticated. Complexity must improve a measurable output, validation strength, decision value or explanatory power. Keep a working fallback for every ambitious component.
