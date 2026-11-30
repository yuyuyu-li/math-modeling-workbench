# Evidence and state contract

## State file

For projects registered with the unified workbench, `project.json` owns contest/year, language selection, manuscript authority and paths. The production `workflow_control/state.json` owns current gates and phase. They have distinct roles: reconcile conflicting contest identities before work, and do not copy historical PASS states to a new contest, language, or revised artifact. Existing state schemas remain readable without destructive migration.

`workflow_control/state.json` should remain small and machine-readable:

```json
{
  "schema_version": 1,
  "contest": {"name": "", "year": "", "problem": "", "division": ""},
  "deadline": {"timezone": "", "at": "", "verified_source": ""},
  "mode": "full",
  "urgency": "normal",
  "current_phase": "F0",
  "gates": {"G0": "PENDING"},
  "checkpoint": {"path": "", "verified_at": "", "hash": ""},
  "authoritative_manuscript": "",
  "blockers": [],
  "completion_status": "IN_PROGRESS",
  "next_action": ""
}
```

Allowed gate states are `PENDING`, `PASS`, `FAIL`, `BLOCKED`, `NOT_VERIFIED`, `STALE` and `NOT_APPLICABLE`. Never use `PASS` as a synonym for “looks reasonable.”

## Evidence ledger

For each consequential artifact, record:

- stable ID and artifact type;
- path or URL;
- origin: `official`, `user`, `derived`, `computed` or `external`;
- source/input hashes and, for web evidence, access date;
- producing command, code revision, parameters, seed and environment when computed;
- verification method, verifier and status;
- downstream artifacts that consume it;
- notes on scope, units, uncertainty and accepted deviations.

Use SHA-256 for local files when practical. Never hash only a filename and treat it as content identity.

## Claim-to-evidence rule

Every key number or recommendation in the abstract and conclusions must map to one authoritative result artifact. Every decisive external factual claim must map to a traceable source. If the evidence is absent, either produce it, weaken the claim, or remove the claim.

## Invalidation

Mark downstream evidence `STALE` when an upstream dependency changes materially:

```text
rules/input -> cleaning -> model specification -> code/run -> results
-> figures/tables -> manuscript -> audits/render -> submission package
```

Cosmetic edits do not invalidate numerical evidence, but can invalidate format/render audits. A changed number, equation, table, figure, citation, page structure or appendix mapping invalidates the checks that depend on it.

## Decision log

Use `workflow_control/decision-log.md` for decisions that cannot be reconstructed from code alone: topic selection, modeling alternatives, assumption acceptance, fallback activation, official-rule interpretation and user approvals. Record date, decision, evidence, rejected options and downstream impact.
