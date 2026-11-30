# Integration and delivery contract

Read this reference before using the main production workflow or creating deliverables.

## One controller, one producer

`$cumcm-champion-workflow` owns F0-F10 state, deadlines, evidence identity and final packaging. `$math-modeling` remains the sole modeling/code/paper producer and executes its own specialist procedures. Do not independently run the same role twice.

Formal writing first enters the workspace `skills/modeling-paper-editor/SKILL.md`. That editor controls writing decisions, official/GitHub calibration and audit routing; the paper role inside `$math-modeling` remains the sole authoritative manuscript writer. Before drafting it builds the internal task-claim-evidence-location ledger defined in `references/roles/论文手/references/证据叙事协议.md`. Controller evidence and hashes may supply the ledger, but workflow-control terminology must never appear in the manuscript.

Before long-form drafting, the editor and paper role apply `skills/modeling-paper-editor/references/官方与GitHub学习协议.md` and `references/roles/论文手/references/获奖论文校准.md`: verify current rules and judge guidance, then compare a small set of recent official showcase papers or provenance-labeled repositories from the same contest or problem family. Store only derived writing decisions and source metadata in internal control records; do not copy protected text, figures, code or problem-specific solutions. During a live contest, current-problem browsing must stay within the current official rules.

Map existing production gates into the controller instead of duplicating them:

| Existing production gate | Controller gate it can satisfy | Additional controller evidence |
|---|---|---|
| M1 modeling review | G2 and the modeling portion of G3 | route comparison, refutation/fallback and current-rule record |
| P1 minimal executable result | G4 | every required sub-question has a real vertical slice |
| P2 programming review | G5 and execution portion of G6 | independent check, robustness/failure boundary and evidence ledger |
| W1 evidence outline | entry condition for G8 | claim-to-result/citation mapping |
| W2 paper review | manuscript portion of G8 | specialist audits, render and submission checks remain G9/G10 |

A mapped PASS is reused only when it targets the same artifact hashes and covers the listed evidence. Never rerun it merely to produce a differently named report.

## Early export smoke test

Before results freeze, an early document pipeline test may use a clearly labeled minimal sample to verify DOCX/PDF conversion, fonts, formulas, figures and page rendering. Label every output `SMOKE_TEST_ONLY` and exclude it from submission candidates. This format-chain test does not satisfy W1/W2/G8 and does not authorize long-form unsupported writing.

## Figures and complexity

Fixed figure counts and generic page/model counts inherited from specialist repositories are quality heuristics, not universal gates. Under this controller, required quantity is determined by current official rules plus the evidence needed to answer every sub-question. Every required answer needs a traceable evidence path; the evidence may be a formula, proof, table, figure, computation or verified source. Never create redundant figures or models only to hit a count.

## Word and PDF authority

For bilingual projects, one selected submission-language manuscript is authoritative; other-language companions and alternate formats derive from the same result/term contract. Read `../../modeling-workbench/references/bilingual-evidence.md`. Match the actual contest profile: MCM/ICM requires English PDF, while CUMCM's national/local requirements govern its own candidate. A user request for Chinese explanation is not permission to replace an English submission, and bilingual support does not require translating every old project.

When the user asks for Word and PDF but not LaTeX, keep the editable DOCX as the authoritative formatted manuscript and render the PDF from that exact DOCX. Record both hashes and the converter/version. Use LaTeX as the authority only when the user or official workflow explicitly selects LaTeX; any DOCX derived from it must be bound to the same source and results. A PDF is a rendered inspection/submission artifact, not an independent manuscript.

Internal names such as `完整论文.docx` are workspace conventions. Copy or rename final submission files exactly as current official rules require, then rerun filename, content, anonymity and hash checks.

## Submission candidate and human gate

Generated work is a `submission candidate`, not permission to submit unchanged. Before `SUBMISSION_CONFIRMED`, the team must review and take responsibility for problem interpretation, model assumptions, numerical conclusions, citations, AI disclosure and the final rendered pages. Record that confirmation without inventing it.

## Package whitelist

Build the submission package from an explicit allowlist derived from current official rules. Default-deny internal artifacts. Unless rules require them, exclude:

- `.agents/` and installed skills;
- `workflow_control/`, audit reports and decision logs;
- local logs, caches, temporary files, smoke-test outputs and backups;
- files containing absolute local paths, usernames, secrets or identity metadata;
- `使用指南.md` and other internal instructions;
- source data/code not requested by the competition.

List every included file with role and SHA-256. Inspect the archive contents after creation; do not trust the command alone.

## Rule evidence ladder

Use the strongest available rule evidence:

1. current official webpage plus downloadable official rule/template;
2. user-supplied official PDF/template with source URL or provenance, access/download time and SHA-256;
3. official organizer notice or archived official page;
4. user attestation, explicitly marked provisional;
5. historical rule, explicitly marked `NOT_VERIFIED` and never treated as current.

If live network verification is unavailable, preserve the strongest supplied artifact, record its hash and the exact manual recheck needed. Eligibility-sensitive uncertainty blocks `LOCAL_PRODUCTION_COMPLETE` but can still permit a `LIMITED_HANDOFF`.

## Topic-score uncertainty

The route-selection skill's numeric gap bands are heuristics. Report input uncertainty and criterion sensitivity; do not imply that 0.05 or 0.20 differences are statistically calibrated. If small changes in subjective criteria flip the choice, call it a practical tie and decide through team fit, a quick prototype or new evidence.
