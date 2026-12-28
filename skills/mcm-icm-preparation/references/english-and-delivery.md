# English reporting and judge-visible evidence

Read the current rule profile first. Keep the existing paper editor and one authoritative manuscript. Native English rewriting must preserve the mathematical meaning, quantitative qualifiers and evidence; do not translate a Chinese template mechanically.

## Summary Sheet

Use the current official template. Fit the summary on its first page at the required readable size; reserve room by editing content, never by shrinking it below the rule. Draft after the key outputs stabilize. State the concrete problem/decision, core modeling contribution, direct findings for required tasks, most useful quantitative comparisons, validation and material limits. A concise connected narrative is usually clearer than listing methods. Avoid unsupported numbers, exaggerated novelty, unexplained acronyms and generic praise. Every number needs a result-table ID and a consistent baseline; not every question requires a decorative percentage.

Test it independently: can a reader identify the task, answer, reason to trust it and practical implication from this page? If not, repair the evidence or organization. A summary is not a substitute for missing answers in the body.

## Body and requested audience material

Structure by the actual problem contract. Explain why each assumption is useful, where each equation comes from, how parameters were obtained, how the algorithm stops, and how results answer the requested decision. The result paragraph should interpret the evidence before discussing extensions. Distinguish feasible/best-found from proved optimal, observed association from a causal effect, and scenario prediction from an observed outcome.

If the problem requests a memo, letter, executive recommendation, graphic or other audience deliverable, include it in the required form inside the allowed page count. Translate numerical results into a recommendation with action, responsible actor, cost, tradeoff, uncertainty and implementation conditions. Do not add these deliverables merely because a past problem asked for them.

Plan page allocation after inspecting the task: summary 1 page; optional navigation and setup kept short; most space for the task answers and their evidence; remaining space for validation, limitations, references and any requested audience material. This is an editable budget, not a fixed section quota. The official 25-page limit includes all solution appendices. Keep enough detail in the PDF for judging without opening internal code or external links.

## Figures and English quality

Use English labels, explicit units, readable exported size, distinguishable curves and truthful scales. Captions say what evidence the figure provides and the conditions of comparison. A spatial map, a tradeoff plot, a calibration panel or a bound table should be chosen by its evidential job. Avoid decorative model galleries, redundant graphics and mismatched dual axes. Verify terms, tense, symbols, digits, dates, units and references after translation; compare abstract, body, tables, figures and conclusions against the same results.

## Freeze and preflight

Before solution stop time: all mathematical/content edits complete; citations resolved; AI disclosure assembled from real records; all pages visually inspected; candidate PDF named correctly, hashed and copied to an allowlisted handoff location. The trailing AI report is not storage for extra solution pages. Do not assume a last-hour formatting edit is permitted after the solution deadline.

Run the helper for machine-detectable defects, then manually check summary layout, headers, minimum font/readability, anonymity including metadata/links, page boundary between solution and AI report, figure clipping, equation glyphs, requested deliverables and citation/AI completeness. A clean helper result is not full compliance certification. Preserve final PDF hash and on-screen submission/portal receipt evidence separately. Upload only when authorized; generated candidates are not evidence of submission.

### Read the report against the exported PDF

1. Match `sha256` to the frozen file. Match `profile_sha256` and `rules_checked_at` to the intended [2027 profile](../../../workbench/profiles/mcm-icm-2027.json). Repeat the check after any authorized pre-freeze edit.
2. Inspect page 1 for an actual single-page summary. The helper recognizes a Summary Sheet label or a standalone Summary heading. It flags explicit continuation on page 2 but cannot detect every overflow or certify use of the official template.
3. Check `references_page` and each source against its use in the body. The helper looks for a standalone References, Bibliography or Works Cited heading followed by readable text. It cannot validate a source or its relevance.
4. For any AI use, match `ai_heading_pages`, `solution_pages` and the optional `ai_tool_pages` to the actual report. Check inline citations, versions, purposes, prompt/output records and team verification. Inspect any screenshots and continuation pages for misplaced solution content. A tool-name match alone cannot verify truthful disclosure.
5. Review `header_manual_check_pages` and `small_font_manual_checks` visually. The latter uses a 0.1 pt measurement tolerance for PDF extraction. The rule still calls for readable type of at least 12 pt.
