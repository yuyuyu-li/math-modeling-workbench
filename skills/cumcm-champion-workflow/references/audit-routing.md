# Audit routing

Audits diagnose the authoritative manuscript; they do not become competing paper writers. Run them when their required inputs are stable enough to make the result useful.

Bind every audit to contest/year, language, role (submission or companion) and exact manuscript version. Chinese-focused writing checks contribute applicable task/evidence/structure questions to English work, not Chinese phrase or paragraph-count requirements. Review English semantics separately. Cross-language factual changes invalidate both sides; label-only translation invalidates relevant render/language checks. Use the selected contest's AI, page and appendix rules throughout.

## During modeling and drafting

| Need | Skill | Minimum input |
|---|---|---|
| Restatement fidelity | `$bzd-problem-restatement` in review mode | complete problem and restatement |
| Problem-analysis logic | `$bzd-problem-analysis-checker` | complete problem and analysis section |
| Candidate model fit | `$bzd-model-dictionary` | problem, data structure and proposed model |
| Assumption necessity/realism | `$bzd-model-assumption-checker` | complete problem, assumptions and model context |
| Mathematical/numerical soundness | `$bzd-model-solution-checker` | problem, model, code/results and validation sections |
| Symbol and unit consistency | `$bzd-symbol-notation-checker` | preferably the complete manuscript |

Run a diagnostic again only after a material repair to the area it covers.

## Final manuscript sequence

1. `$bzd-model-solution-checker` after authoritative results and model sections freeze.
2. `$bzd-abstract-checker` after conclusions and key numbers freeze.
3. `$bzd-reference-appendix-checker` with paper, code, data, sources and appendix files.
4. `$bzd-paper-format-checker` on the final Word/PDF version under current official rules.
5. `$bzd-ai-usage-disclosure` from truthful usage records when applicable.
6. `$bzd-paper-aigc-auditor` only as an advisory integrity/quality audit: verify citations, numbers, terminology, model rationale and templated prose. Do not claim detector certainty or rewrite solely to evade detection.

After any repair, rerun the affected audit and every downstream render/package check. Do not merge scores from different manuscript versions.

## Finding priorities

- `P0`: eligibility, fabricated evidence, code/result mismatch, identity or secret leakage;
- `P1`: wrong task answer, invalid model/result, missing required material or non-reproducible core result;
- `P2`: important consistency, robustness, citation or presentation defect;
- `P3`: local wording, typography or polish.

Repair root causes in priority order. A single upstream correction may close several downstream findings; deduplicate before editing.
