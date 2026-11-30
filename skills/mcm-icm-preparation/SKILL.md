---
name: mcm-icm-preparation
description: Prepare for COMAP MCM/ICM, verify current rules, transfer evidence-based lessons from official contest papers, and adapt topic selection, validation, English reporting and PDF preflight. Use for 美赛备赛 or MCM/ICM projects; not for unrelated CUMCM-only section edits.
---

# MCM/ICM preparation and contest profile

This is a contest adapter for the existing production stack, not a second controller or manuscript writer. Its persistent files improve future workflow decisions; they do not change model weights or guarantee awards.

Shared project and bilingual management now enter `../modeling-workbench/SKILL.md`. Chinese is supported for working/companion materials; English remains the required MCM/ICM submission language. Read the selected project's configuration, not a directory name, and use the shared year-specific machine profile. Preserve the dated rule snapshot below as history; revalidation is a distinct act.

## Entry and authority

1. Establish the target year and whether this is preparation, historical practice, or a live contest. On 2026-11-08 the next published contest is 2027; do not silently apply that year forever.
2. Read [official-rules.md](references/official-rules.md) and recheck the organizer links before registration, a live contest, or final delivery. Preserve a dated source snapshot and its hash. A stored profile is historical evidence, not automatic current clearance. If inaccessible, continue preparation but mark affected live eligibility/submission checks `NOT_VERIFIED`.
3. For end-to-end production, use `../cumcm-champion-workflow/SKILL.md` as sole controller. For writing enter `../modeling-paper-editor/SKILL.md`; existing math-modeling roles remain producers. This adapter overrides CUMCM-specific defaults only where current MCM/ICM rules differ. Do not use the deprecated controller.
4. Before using specialist Chinese AI-disclosure or format checks, substitute the MCM/ICM profile: English report, COMAP summary sheet, COMAP AI report, one PDF. Do not add Chinese competition cover sheets, commitment pages, separate AI PDF, MD5 workflow or code ZIP to the submission unless target official rules require them.

## Read only what is needed

- Learning from the 2026 national showcase: [paper-lessons-2026.md](references/paper-lessons-2026.md). The record distinguishes abstract inspection, body-page sampling and unverified computation/awards. Never say all papers were fully read or reproduced.
- Topic choice, modeling and verification: [model-and-validation.md](references/model-and-validation.md). Match evidence to the claim, not to a fixed model count.
- Summary sheet, audience deliverables and final English report: [english-and-delivery.md](references/english-and-delivery.md).
- Training and the contest clock: [training-and-time.md](references/training-and-time.md). Training milestones are targets until real artifacts exist.

## Working contract

For each question record requested output, decision maker, available information at decision time, model, baseline, verification and result location. Build a minimal end-to-end calculation before adding complexity. Preserve failed hypotheses and solver limits; distinguish a feasible solution, a bounded solution and a proved optimum. Use held-out evidence and actual costs, not only fitting metrics.

At training handoff give actual artifacts and the next evidence gap. At contest handoff apply the controller's gates, and include task-specific requested letters/memos alongside the scientific report. Do not start automatic external submission or mark receipt without human/platform evidence.

## PDF preflight helper

Requires Python with `pdfplumber`. Run on the final candidate (not the authoritative source):

```powershell
python skills/mcm-icm-preparation/scripts/preflight_pdf.py path/to/0000000.pdf --control-number 0000000 --ai-used yes --ai-report-start 26 --output work/preflight.json
```

`--ai-report-start` is the actual one-based page where the trailing AI report begins; it may start before page 26 when the solution is shorter. Omit it if no AI was used. Never choose a boundary just to evade the limit. The helper checks file size, name, page counts, extractability, likely page headers, metadata and visible font-size warnings. It cannot certify English quality, anonymity, mathematical correctness, full AI disclosure or visual layout. It always returns a manual-review list. A numeric header or AI phrase anywhere in a page is insufficient to prove compliance. The accepted report headings include the current policy PDF's `Report on Use of AI Tools` and the instructions page's `Report on Use of AI`.

Before final packaging, record the exact PDF hash and independently inspect every page, references, AI report, personal identifiers, fonts and figures. Stop editing at the solution deadline; the following upload hour is not writing time.
