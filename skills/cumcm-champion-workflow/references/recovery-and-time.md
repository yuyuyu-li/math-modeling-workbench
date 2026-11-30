# Recovery and deadline strategy

## Resume reconstruction

1. Inventory current problem files, code, data, results, figures, manuscripts, audits and exported packages.
2. Recompute or verify hashes for authoritative artifacts.
3. Reconstruct dependency order from the evidence ledger; if the ledger is missing, infer it conservatively and label uncertainty.
4. Locate the earliest failed, stale or unverified gate. Continue there instead of restarting passed work.
5. Preserve user-authored files and unrelated changes.

## Checkpoint policy

A checkpoint is an immediately reviewable submission candidate, not merely the newest draft. It needs a readable manuscript, required attachments, anonymity check, known rule status and a manifest. It becomes eligible for actual submission only after the human review gate in `integration-and-delivery.md`. Preserve at least the latest verified checkpoint while improving a copy.

Suggested allocation by fraction of usable contest time, adjusted to actual complexity:

- first 10%: rules, input inventory, topic/route decision;
- by 25%: executable baseline for every required question;
- by 50%: authoritative main results and core verification;
- by 70%: complete evidence-backed manuscript draft;
- by 85%: rendered, anonymous Checkpoint V1;
- final 15%: high-impact repairs, audits, package and manual upload checks.

These are risk-control targets, not official rules. If the project starts late, enter `rescue` mode and produce a verified checkpoint before optional sophistication.

## Fallback activation

Each ambitious route should define a measurable trigger, action and latest switch time. Activate the fallback after two evidence-equivalent failures or when the remaining time threatens the next checkpoint. Do not keep retrying with cosmetic parameter changes.

## Change impact

- Rule/input changes invalidate all affected downstream work.
- Cleaning/feature changes invalidate models, results, figures and manuscript claims.
- Model/code/parameter changes invalidate results onward.
- Result changes invalidate figures, tables, manuscript and audits.
- Manuscript changes invalidate applicable text/format/render/package audits.
- Packaging-only changes require manifest, archive and filename rechecks.

Record accepted deviations with source, reason, risk owner and affected artifacts.
