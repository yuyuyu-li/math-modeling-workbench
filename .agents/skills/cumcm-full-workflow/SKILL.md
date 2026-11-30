---
name: cumcm-full-workflow
description: Orchestrate a complete CUMCM or comparable mathematical-modeling competition project when the user wants end-to-end execution, coordinated use of route-selection/modeling/visualization/paper/audit skills, deadline-aware recovery, or national-award-oriented quality control. Do not invoke for a single isolated calculation, plot, or section check unless the user asks to place it in the full workflow.
---

# CUMCM Full Workflow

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

Choose one mode:

- `full`: complete contest workflow from rules and topic selection to final package;
- `resume`: reconstruct state from existing artifacts and continue at the earliest invalid gate;
- `rescue`: protect a submittable version first, then repair the highest-impact defects;
- `stage`: run only the requested stage and its directly affected gates.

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

For `full`, `resume` and `rescue` modes, maintain:

- `workflow_control/state.json` — stage, gate status, deadline, checkpoint and next action;
- `workflow_control/evidence-ledger.json` — authoritative inputs, commands, outputs, hashes and verification status;
- `workflow_control/decision-log.md` — model choices, rejected alternatives, rule decisions and user approvals.

Read [evidence-and-state.md](references/evidence-and-state.md) before creating or updating these files. Do not create them for a small `stage` request unless persistent state is useful.

## Specialist routing

Actually read the selected specialist's `SKILL.md` before using it.

- Multiple candidate problems or uncertain route: `$math-modeling-contest-route-selection`.
- End-to-end analysis, implementation and paper production: `$math-modeling` as the sole primary production workflow.
- Model suitability question: `$bzd-model-dictionary`.
- Standard EDA and figures: `$科研可视化工具` inside `$math-modeling`.
- Template-driven advanced figure from CSV/XLSX/XLS: `$modelviz-skill` only when its catalog materially improves the result and its runtime is available.
- PDF, spreadsheets, Word or LaTeX: `$pdf`, `$Excel工具`, `$DOCX工具` or `$LaTeX工具` as required.
- Literature search: `$双引擎论文搜索`; verify decisive sources at the original publication or official source when possible.
- Section and final audits: route through [audit-routing.md](references/audit-routing.md).

`$论文手` is the sole formal-paper writer. Review skills diagnose and return actionable findings; they do not silently replace the authoritative manuscript. After a repair, rerun every invalidated downstream gate.

## Full workflow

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

Report completion only when every applicable gate is `PASS` and the final files match the same evidence versions. The final handoff must state:

- contest/rule version and verification source;
- selected route and material rejected alternatives;
- actual execution and verification evidence;
- authoritative paper and submission files;
- audit results and any accepted deviations;
- remaining `BLOCKED`, `NOT_VERIFIED` or manual submission steps.
