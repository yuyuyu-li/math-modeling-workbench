---
name: cumcm-champion-workflow
description: Orchestrate complete CUMCM and MCM/ICM projects in Chinese or English using contest-specific rules, reproducible computation, one authoritative manuscript, audits and deadline-aware recovery. Do not force a full workflow on an isolated calculation or section check.
---

# Unified CUMCM and MCM/ICM Workflow

The historical skill name/path is retained for compatibility. Read `../modeling-workbench/SKILL.md` for project context and contest/language adaptation before full production. Project `project.json` and its rule profile select the contest/year and working/submission language; do not assume CUMCM or Chinese from this directory name. Workspace skill maintenance does not execute competition gates or alter old evidence states.

Coordinate the installed modeling skills as one evidence-driven competition workflow. This skill is the controller, not a second modeling or writing engine. Delegate domain work to the specialized skills, keep one authoritative state, and prevent duplicated writers or contradictory audits.

National-award-oriented means stricter verification and clearer judge-visible evidence. Never promise an award, fabricate results or citations, or treat historical patterns as current official rules.

## Start and scope

At the first progress update, identify what is known and what remains unverified:

- `PROJECT_ROOT`, contest, year, problem letter and division;
- complete problem files and attachments;
- team strengths, available software and solver constraints when relevant;
- deadline/time remaining and requested deliverables;
- current stage and whether a usable checkpoint already exists;
- source and status of current official rules.

Ask only for a missing choice that materially changes the result. Otherwise inventory available files and proceed with a clearly labeled assumption.

Choose one scope mode:

- `full`: complete contest workflow from rules and topic selection to a submission candidate package;
- `resume`: reconstruct an existing project and continue at the earliest invalid gate;
- `stage`: run only the requested stage and its directly affected gates.

Separately set urgency to `normal` or `rescue`. Use `rescue` when no verified checkpoint exists and either less than 25% of contest time remains or the next normal milestone cannot be reached with at least 15% of contest time reserved for render, audit and upload checks. The user may request rescue earlier. Rescue is valid even when the project has no prior artifacts: build the smallest complete verified route first.

Do not force the full workflow on an isolated task.

## Authority and truth rules

Resolve conflicts in this order:

1. the target contest's current official rules and templates;
2. the user's explicit choices and supplied facts;
3. this orchestration contract;
4. the currently invoked specialist skill;
5. historical papers, heuristics and repository defaults.

Record the source and access date for rule-dependent decisions. A repository's suggested page count, figure count, model count or score threshold is a quality heuristic unless the current official rules explicitly require it.

Treat inputs as read-only. Put generated artifacts in the project workspace, never in installed skill directories. Do not claim a run, check, citation, render or PASS without observable evidence. Mark unavailable checks as `BLOCKED` or `NOT_VERIFIED`, not as passed.

Use AI only within the contest's current rules. Preserve truthful AI-use records and invoke `$bzd-ai-usage-disclosure` when disclosure is required. Never use an AIGC audit to conceal prohibited assistance or defeat a detector.

## State and evidence

For `full` and `resume` modes at either urgency, maintain:

- `workflow_control/state.json` — stage, gate status, deadline, checkpoint and next action;
- `workflow_control/evidence-ledger.json` — authoritative inputs, commands, outputs, hashes and verification status;
- `workflow_control/decision-log.md` — model choices, rejected alternatives, rule decisions and user approvals.

Read [evidence-and-state.md](references/evidence-and-state.md) before creating or updating these files. Do not create them for a small `stage` request unless persistent state is useful.

## Specialist routing

Actually read the selected specialist's `SKILL.md` before using it.

- MCM/ICM preparation or production: first read `../mcm-icm-preparation/SKILL.md` for current-year rules, English reporting, AI disclosure and single-PDF submission differences. This remains the sole controller; the adapter does not start another workflow. For 2026 CUMCM showcase calibration, use that adapter's dated paper-lessons reference and preserve its actual reading/verification scope.

- Multiple candidate problems or uncertain route: `$math-modeling-contest-route-selection`.
- End-to-end analysis, implementation and paper production: `$math-modeling` as the sole primary production workflow.
- Model suitability question: `$bzd-model-dictionary`.
- Standard EDA and figures: `$科研可视化工具` inside `$math-modeling`.
- Template-driven advanced figure from CSV/XLSX/XLS: `$modelviz-skill` only when its catalog materially improves the result and its runtime is available.
- PDF, spreadsheets, Word or LaTeX: `$pdf`, `$Excel工具`, `$DOCX工具` or `$LaTeX工具` as required.
- Literature search: `$双引擎论文搜索`; verify decisive sources at the original publication or official source when possible.
- Section and final audits: route through [audit-routing.md](references/audit-routing.md).

Read [integration-and-delivery.md](references/integration-and-delivery.md) before delegating to `$math-modeling`, exporting Word/PDF, creating a checkpoint, or packaging files. It maps the two gate systems and resolves specialist defaults that would otherwise conflict.

Formal-paper work first enters `skills/modeling-paper-editor/SKILL.md`; the editor owns writing decisions, source calibration and audit routing. `$math-modeling-paper-writer`（论文手）is the sole authoritative-manuscript producer. Review skills diagnose and return actionable findings; they do not silently replace the manuscript. After a repair, rerun every invalidated downstream gate.

## Full workflow

For model design, numerical verification and result interpretation, read the relevant branch of the shared [model validation protocol](../../.agents/skills/math-modeling/references/模型验证协议.md). Pass its applicable checks to the modeling, programming and writing roles within their existing artifacts.

Before solving, run [plan-check](../modeling-workbench/references/planning.md) when a question plan is available. Trace baselines, information dates and fallback triggers. Use the [LP, MILP and flow checks](../modeling-workbench/references/operations.md) or [paired stocking simulations](../modeling-workbench/references/scenarios.md) only within their assumptions. Before accepting the paper, recheck [the frozen evidence and exported PDF](../modeling-workbench/references/evidence.md). Missing versions invalidate the affected downstream gates. Keep synthetic exercise status separate from the competition gates.

When forecasting a regular univariate series, [check observation timing and run rolling validation](../modeling-workbench/references/forecast.md). Set the decision horizon before fitting. Preserve poor holdout results and treat any later tuning as requiring a new test period.

For single closed tours, [check the route assumptions](../modeling-workbench/references/tour.md) before solving. Report visit coverage, return cost, baseline and optimality evidence. Keep time windows, multiple vehicles and capacity constraints in their own models.

When bounded integer linear plans or sample-level predictions and a baseline are available, apply the [numerical and manuscript checks](../modeling-workbench/references/solution-check.md) before promoting claims. Inspect counterexamples, coverage and unresolved limitations. This does not replace domain validation.

For `full` mode, read [workflow.md](references/workflow.md) and execute its phases in dependency order. Before accepting any result or manuscript, read [quality-gates.md](references/quality-gates.md).

Core sequence:

```text
rules/input preflight -> topic and route -> problem/model contract
-> minimal executable baseline -> full computation -> independent verification
-> result/figure contract -> formal paper -> specialized audits
-> Word/PDF render inspection -> anonymous submission package
```

Never start long-form writing before the essential model outputs are real and verified. Never delay the first end-to-end export until the final hours.

## Time, recovery and stale work

For a live deadline, interrupted project, or material upstream change, read [recovery-and-time.md](references/recovery-and-time.md).

- Maintain the latest verified, immediately submittable checkpoint.
- Prefer a complete verified baseline over an unfinished ambitious route.
- A changed rule, input, cleaning method, model equation, parameter, code path, result, figure or manuscript invalidates dependent evidence.
- Stop retrying the same failed approach after two evidence-equivalent failures; switch to the documented fallback or ask for the decision that changes the route.

## Completion

Use distinct completion labels:

- `LOCAL_PRODUCTION_COMPLETE`: every applicable local production and audit gate passes; manual review/upload may remain.
- `LIMITED_HANDOFF`: a useful candidate exists, but one or more required gates are `BLOCKED` or `NOT_VERIFIED`.
- `SUBMISSION_CONFIRMED`: the team completed required human review and the official platform or submission channel confirmed receipt. Never infer this state.

Report `LOCAL_PRODUCTION_COMPLETE` only when every applicable local gate is `PASS` and the final files match the same evidence versions. The final handoff must state:

- contest/rule version and verification source;
- selected route and material rejected alternatives;
- actual execution and verification evidence;
- authoritative paper and submission files;
- audit results and any accepted deviations;
- remaining `BLOCKED`, `NOT_VERIFIED` or manual submission steps.
