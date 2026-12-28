---
name: modeling-workbench
description: Manage the local mathematical-modeling workbench across CUMCM and MCM/ICM, project setup, Chinese/English evidence alignment, contest profiles and readiness checks. Use for workbench upgrades, project inventory or bilingual contest configuration; isolated calculations remain specialist tasks.
---

# 数模统一工作台 / Unified modeling workbench

This entry selects project context and routes work. `../cumcm-champion-workflow/SKILL.md` remains the sole competition controller (its name is retained for compatibility); `../modeling-paper-editor/SKILL.md` remains the writing entry. Do not run another controller or create rival manuscripts.

## Establish the project context

- Workspace root holds shared skills and `workbench/manage.py`; each project root holds `project.json`. Resolve the workspace from this skill's location, never assume a nested project's current directory contains shared skills.
- Read project configuration before using contest defaults. Contest/year, working language, submission language and enabled companion languages are separate choices. Both `zh` and `en` are supported; producing both is needed only when requested. Existing projects retain their contest and evidence. Cross-contest reuse creates a new project/contract; renaming a national-contest solution does not make it a MCM solution.
- Run `python <workspace>/workbench/manage.py discover` for inventory, `list` for registered roots, `doctor` for runtime availability, and `check --all` or `check <id>` for configuration/evidence gaps. Reports are not mathematical or submission clearance. `PENDING` remains pending even if a command exits zero.
- New projects: `init <id> --contest cumcm|mcm-icm|practice --year <year> --working-language zh|en [--submission-language zh|en] [--mode prepare|practice|live|review]`. IDs are lowercase ASCII. Creation refuses existing directories; never overwrite data, states or a paper to migrate it.
- Register a scalar from an existing JSON output with `result-add <id> --result-id <stable-id> --source <relative-json> --key <field> [--key <nested-field>] --unit <unit> --scope <scope>`. It writes only the result registry, preserves the source, and marks PROVIDED. Existing IDs require explicit `--replace`; changed result-contract hashes invalidate translation bindings.
- Bind existing language files with `bind-translation <id> --target <relative-file> --target-language zh|en [--result-id <id>]`. The configured authoritative manuscript is the source. It writes version metadata only and always leaves HUMAN_REVIEW_PENDING. Updating an existing binding requires `--refresh` and resets any earlier review; it never translates or edits the manuscripts.
- Existing root project is registered as `cumcm-2026-c-legacy`; compatibility configuration adds result/translation registries without changing legacy calculation outputs or gate records. Old PASS states are historical claims until version-bound evidence is checked; they are never copied to a new language/contest.

Preserve the root workbench `使用指南.md`; installed production skills' default copy operation must not replace this established guide. Refer to it or copy the installed guide under a distinct project-local name when needed. Configured `consistency_checks`, `asset_integrity` and `legacy_input_manifest` make known version differences, invalid figure headers and missing old input files observable without rerunning or rewriting historical results. Header checks are limited file checks, not complete image rendering.

## Contest and language contracts

Read [contest-and-language.md](references/contest-and-language.md) before model/paper/package work. Machine profiles live in `../../workbench/profiles/`. Do not extend a profile to another year. Source-read status of a shared profile is different from a project's dated rule review; record local snapshot hashes and current/local additions for live use.

For MCM/ICM additionally read `../mcm-icm-preparation/SKILL.md`; its 2026-paper learning record retains its limited inspection scope. For CUMCM use the source-bound profile, no MCM appendix/page defaults. For practice, no official eligibility/submission certification is possible. Never blanket-translate paper layout across contests.

Read [bilingual-evidence.md](references/bilingual-evidence.md) before translating or exporting both languages. One authoritative manuscript in the selected submission language owns claims; another language is an explicitly derived companion. They share result IDs, symbols, units, source data, code and figure data. A hash match proves version binding only, not semantic accuracy or numerical correctness.

## Production and review routing

For a first end-to-end exercise, run `practice <new-id>` in a fresh project. Use [the inventory handout](../../workbench/examples/inventory-report/README.md) to inspect the expected output and [the recovery guide](../../workbench/使用指南.md) to resume. Never point this exercise at a live or historical project.

After route selection, map each question, alternative, baseline, fallback and data availability to a [decision-time plan](references/planning.md). Run `plan-check` before using the results. For a bounded LP, mixed-integer linear program or capacitated single-commodity flow, follow [operations research checks](references/operations.md). Report independent bounds separately from solver status. For discrete one-period stocking, use [scenario-check](references/scenarios.md) to contrast expected loss, simulation error and decision sensitivity.

Before drafting claims, follow [the evidence ledger](references/evidence.md). Freeze reviewed results, units, CSV cells, figure references, code and anchors for the summary and conclusion. Use `evidence-check` after changes. On a configured 2027 MCM/ICM project, run `pdf-check` against the exported PDF and keep the manual-review list.

For a single regular series with observations available at each period end, use [rolling forecast comparisons](references/forecast.md) with `solution-check` and `kind=forecast`. Fix horizon and season from the task. Separate validation selection, terminal holdout and future forecasts. Retain baseline losses and warnings, including deterioration.

For a single closed tour visiting every stop once, read [tour planning](references/tour.md) and use `solution-check` with `kind=tour`. Check that fixed costs and unconstrained visits fit the task. Keep candidate, best feasible route, bound and proof distinct.

For bounded integer linear plans or paired sample-level predictions, use [solution-check](references/solution-check.md) to recompute feasibility, objective or held-out errors and optionally check selected manuscript values. Build the model from the original requirements. Distinguish a successful check from a better solution and from proven optimality. Keep source versions and unresolved assumptions with the result.

When learning a creator's modeling tutorials or evaluating their recommended tools, read [creator-learning.md](references/creator-learning.md). Track actual content coverage and repository identity before transferring useful methods into existing roles. For authorized measurable tuning, its experiment contract keeps baseline, evaluator, validation split and failed trials traceable.

For existing experiment outputs, read [experiment-evidence.md](references/experiment-evidence.md) and use `experiment-check <id> --contract <project-relative-json> [--report-language zh|en]`. It compares frozen versions, paired repetitions, units and declared constraints without running code or changing files. Retaining a provided candidate never certifies independent execution, leakage absence, mathematical correctness or submission readiness.

- Full solving/resume/final acceptance: the existing controller → math-modeling specialists.
- Section writing/rewriting: paper editor → existing paper writer. English is supported for either contest's working materials, not only for MCM. Use native, concise prose in the target language; translate meanings and qualification, not word order.
- Mathematical checks: the existing model/assumption/symbol/reference specialists on original-language material. A Chinese-only style checker must not impose Chinese idioms on English text or certify English language quality. Apply its evidence questions where appropriate, then do a separate English review.
- DOCX/LaTeX/figures: read existing tool skills, use target-language fonts and captions, render and inspect actual outputs. Code and raw figure data remain shared. Do not duplicate computation merely to relabel a plot.
- Skill/workbench maintenance: change only shared tooling and instructions within authorized scope. Do not start solving a contest, claim production gates or generate paper placeholders as finished work.

For stronger modeling, solving or evidence-based writing, route the selected role through the shared [model validation protocol](../../.agents/skills/math-modeling/references/模型验证协议.md). It supplies problem-specific checks for optimization, prediction, mechanisms and evaluation, and maps their evidence to the strength of paper conclusions.

The workbench's dependency/skill manifest can be refreshed after validated changes, while dated past test results remain historical. Complete this upgrade through actual behavior tests and a bounded independent forward scenario when skill-creator calls for it. Do not characterize either as an award benchmark.

Use `workbench/verify.py --evidence-dir <new-workspace-relative-run-directory>` to execute the current suite with immutable run evidence, then `workbench/refresh.py --evidence-dir <same-directory>`. Refresh rejects missing, failed, modified or stale evidence; it must not stamp current hashes onto an old JUnit result as if current tests ran. Optionally attach a real independent review record using --review-record; attachment does not rerun it. Test fixtures and CLI smoke text are synthetic and never counted as completed competition papers.
