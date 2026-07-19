---
name: skill-diet
description: Audit locally installed Codex, Claude Code, Agents, and Grok skills for overlapping functionality, detected usage recency, long-idle tools, and declared paid-service dependencies. Use when the user asks to clean up, deduplicate, compare, organize, remove, or reduce spending on installed Skills. Report evidence first; never delete automatically.
---

# Skill Diet

Audit installed Skills without executing them or sending their contents anywhere.

## Run the inventory

Run:

```powershell
python scripts/skill_diet.py audit
```

If `python` is unavailable, use the active workspace's bundled Python executable. Add one or more explicit roots when needed:

```powershell
python scripts/skill_diet.py audit --root "C:\path\to\skills"
```

Use `--json` for machine-readable output and `--output <path>` to save the report.

The script:

- discovers `SKILL.md` files under common local Skill directories;
- resolves symlinks so mirrored installations are not counted twice;
- finds actual Skill-instruction reads in supported local task logs;
- marks usage as detected, old, or unknown rather than treating file timestamps as usage;
- produces lexical overlap candidates for semantic review;
- flags declarations of external services that may involve payment, without claiming the user has a subscription.

## Review overlap candidates

For every overlap pair above the report threshold:

1. Read both complete `SKILL.md` files.
2. Compare triggers, supported outputs, bundled scripts, external dependencies, and unique capabilities.
3. Classify the relationship:
   - `duplicate`: the same user request would normally trigger either Skill and one adds no meaningful capability;
   - `partial overlap`: they share a task but each has a distinct use;
   - `complementary`: they belong to the same domain but solve different stages;
   - `false positive`: wording is similar but the jobs differ.
4. Name the Skill to retain and explain why. Prefer the safer, broader, actively used, locally executable, and better-maintained option. Do not prefer a Skill only because it has a more polished description.

Treat the script's similarity score only as candidate generation, never as the final decision.

## Interpret usage age

- `0-15 days`: recently used; normally keep.
- `16-30 days`: observation list; do not recommend removal without confirmed duplication or another concrete reason.
- `over 30 days`: review candidate, not automatic waste.
- `no detected use`: unknown. Local logs may be incomplete, archived, disabled, or created by another client.

Never use `LastWriteTime`, access time, or installation date as proof that a Skill was used.

## Make recommendations

Use exactly these decision groups:

### Keep

List unique or recently used Skills. Give one concrete reason per Skill.

### Watch for 15 days

List Skills that have been idle for 16-30 days, have uncertain usage evidence, or partially overlap another Skill. State what would justify keeping them.

### Removal candidates

Recommend removal only when at least two of these are true:

- no detected use for more than 30 days;
- confirmed duplicate of a named retained Skill;
- depends on a paid service the user no longer needs;
- has no unique scripts, workflow, output, or integration;
- is an obsolete mirror or broken entry.

For each candidate, show:

- exact path;
- last detected use and evidence source;
- overlapping retained Skill, if any;
- unique functionality that would be lost;
- recommendation confidence: high, medium, or low.

### Possible subscription review

List only services declared by the Skill. Say `possible paid-service dependency`, not `subscription waste`, unless the user supplies billing evidence. Recommend checking the account's billing page; do not cancel anything.

## Safety boundary

The default operation is read-only. Do not delete, disable, move, unlink, or edit installed Skills during an audit.

If the user chooses specific removal candidates:

1. Restate their exact names and resolved paths.
2. Ask for confirmation immediately before changing files.
3. Quarantine them in a recoverable local folder instead of permanently deleting them.
4. Report the quarantine location and restoration method.

Never accept an ambiguous instruction such as “delete them all.”

