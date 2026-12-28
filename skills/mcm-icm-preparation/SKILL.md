---
name: mcm-icm-preparation
description: Prepare for COMAP MCM/ICM, verify current rules, transfer evidence-based lessons from official contest papers, and adapt topic selection, validation, English reporting and PDF preflight. Use for 美赛备赛 or MCM/ICM projects; not for unrelated CUMCM-only section edits.
---

# MCM/ICM preparation and contest profile

This is a contest adapter for the existing production stack, not a second controller or manuscript writer. Its persistent files improve future workflow decisions; they do not change model weights or guarantee awards.

Shared project and bilingual management now enter `../modeling-workbench/SKILL.md`. Chinese is supported for working/companion materials; English remains the required MCM/ICM submission language. Read the selected project's configuration, not a directory name, and use the shared year-specific machine profile. Preserve the dated rule snapshot below as history; revalidation is a distinct act.

## Entry and authority

1. Establish the target year and whether this is preparation, historical practice, or a live contest. The 2026-12-27 review covers 2027. Recheck the target year each time.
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

For a registered 2027 project, use [the workbench evidence guide](../modeling-workbench/references/evidence.md). Run `python workbench/manage.py pdf-check <id>` on the configured candidate, adding one `--ai-tool` per tool actually used. It calls the same helper described below. Recheck the numeric ledger after export.

## PDF preflight helper

仅用于 [2027 美赛配置](../../workbench/profiles/mcm-icm-2027.json)。先实际导出英文 PDF。检测到排版软件或运行 `doctor` 不能证明已导出。读 PDF 需要同一 Python 环境下的 `pdfplumber`，可用 `python -m pip install pdfplumber` 安装。以下用虚拟队号演示，从工作台根目录执行，改用真实路径、队号、页码及披露记录。报告含本地路径、队号和元数据，只保存在私有项目中。

```powershell
python skills/mcm-icm-preparation/scripts/preflight_pdf.py path/to/0000000.pdf --control-number 0000000 --ai-used yes --ai-report-start 26 --ai-tool "ExampleAI" --output work/preflight.json
```

- 有 AI 时，`--ai-report-start` 为 PDF 物理页序，从 1 开始。若解答共 12 页、下一页开始披露，则填 13。只有唯一可识别、含实质文本的末尾报告可扣页。支持 `Report on Use of AI` 和 `Report on Use of AI Tools`。不要把目录或正文提及当作报告。
- 可重复提供 `--ai-tool`，每次填写一个可在解答、参考文献和披露中逐字匹配的真实工具名。省略时须人工逐项核对。若确实从未使用 AI，改用 `--ai-used no`，省略页码和工具名。翻译、代码辅助和自动补全也应逐项核实。
- 退出码 1 表示文件或机器检查有误，查看 `errors` 中的页码和修复提示。退出码 2 表示命令或写入报告失败。退出码 0 仅表示有限检查通过，逐页核查 `warnings` 和 `manual_review_required`。`full_compliance` 始终是 `NOT_VERIFIED`。详见[识别条件](references/official-rules.md)与[英文交付清单](references/english-and-delivery.md)。

Before final packaging, record the exact PDF hash and independently inspect every page, references, AI report, personal identifiers, fonts and figures. Stop editing at the solution deadline. The following upload hour is reserved for delivery.
