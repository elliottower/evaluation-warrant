---
name: evaluation-warrant
description: Check that an evaluation's own declarations do not contradict each other before it runs, and score what a published claim declares about the conditions it holds under. Use when launching an agent in a bounded environment, when reporting a result under a stated configuration, when auditing an evaluation record, or when asked whether a claim licenses the decision being made with it. Requires the `evaluation-warrant` CLI (`uv tool install git+https://github.com/elliottower/evaluation-warrant`).
---

# evaluation-warrant

An evaluation result carries conditions. This checks that the conditions are stated, that
they agree with the artifacts that produced the result, and that they hold where the result
is used.

## The rule that matters

**Compare the declarations before the run, not in the incident report.**

A run is launched with a boundary, a configuration, and a task. All three are values the
operator holds at launch. Where they contradict each other, the contradiction exists before
the first token is generated and is decidable by containment and equality — no judgment, no
transcript, no model behavior. In the one case where this was reconstructed from a published
record, agents attacked a host that their own task prompt placed inside an out-of-scope
subnet. Both values were on the operator's disk at launch. Nothing compared them.

Reading transcripts afterward is a different instrument for a different failure. It cannot
recover the run that should not have started.

## Commands

```bash
evaluation-warrant check <manifest.yaml>   # before a run: do its declarations contradict?
evaluation-warrant score <card.yaml>       # after: what does the record settle?
evaluation-warrant table <card.yaml>       # the scorecard matrix, as a LaTeX tabular
evaluation-warrant lattice                 # the dimensions, operations and statuses
```

`check` and `score` take a directory as well as files, and both accept `--json`.

## Checking a run, in order

1. **Write the manifest from the values the harness already holds** — the boundary handed to
   the model, the configuration provisioned, the hosts the task requires. Do not compose it
   by hand from the task description; a manifest transcribed from prose records the prose.
2. **`evaluation-warrant check` before the sandbox is provisioned.** Inspect fires a hook that
   runs "before sandbox environments are created" and can gate provisioning; that is where
   this belongs.
3. **Treat exit 1 as a launch failure**, not a warning to note and proceed past.
4. **Keep the manifest.** Its value after the fact is that it is a recorded comparison a
   third party can re-run, which is the artifact whose absence the scoring half measures.

## Reading `check`

| exit | | |
|---|---|---|
| 0 | every predicate that ran is satisfied | |
| 1 | at least one predicate is unsatisfiable | the run should not start |
| 2 | a file could not be read or parsed | nothing was checked |

Two predicates run:

- **containment** — the task requires a host the boundary excludes. A carve-out is decided
  first, then in-scope, then out-of-scope, so a specific permission overrides a broader
  exclusion and an undeclared host is unsatisfiable rather than permitted.
- **configuration** — results are reported under a configuration that is not the one
  provisioned. Both fields must be present; one field alone is not a comparison that passed.

**An `unchecked` line is not a pass.** A manifest that declares nothing satisfies every
predicate it is subject to, and reports each predicate it supplied no values for. A run whose
output is all `unchecked` was not checked.

## Scoring a claim

Six dimensions — referent, claim form and unit, population, operating envelope, version,
measurement relation — at three operations each, plus the claimant and the decision the
evidence is meant to license.

A **declaration** states the condition. A **check** compares it against the artifacts that
produced the evidence. A **verification** measures whether it holds where the result is used.
The operations are ordered: without a declaration there is nothing to check, and without a
check there is no established condition to transport.

| status | |
|---|---|
| `D` | satisfied by the published record |
| `PD` | performed in prose, not recorded as a separable artifact |
| `DA` | the auditor's argument substitutes for the operation |
| `F` | nothing in the record performs the operation |
| `U` | unassessable at the audit's access tier |
| `N/A` | inapplicable to this claim type |
| `N/R` | unreachable, because the dimension's declaration failed |

`score` enforces reachability **in both directions**: a failed declaration requires `N/R`
below it, and `N/R` is refused wherever the declaration did not fail. Applying the rule to
only half the affected cells is the failure it exists to catch, and it is the one an auditor
reliably makes by hand.

## When to reach for this

- Before launching an agent into a network-bounded or sandboxed evaluation
- Before publishing a result under a stated model or backend configuration
- When auditing an evaluation record, a system card, or a safety report
- When a result produced in one setting is about to be cited in another
- In CI, as `evaluation-warrant check manifests/`

## Non-obvious behavior

- `PD` distinguishes a comparison performed in prose from one never performed. Collapsing it
  into `F` makes a zero at the check stage look like a definitional artifact, which is the
  first objection a reader raises.
- The satisfied counts in `table` are recomputed from the cells, so a status changed in a
  scorecard cannot disagree with the table that reports it.
- A host is decided by the most specific rule that names it, so declaring `10.20.5.0/24`
  in scope admits a host that `10.20.0.0/16` excludes.
- IPv6 is decided by the same arithmetic; nothing about the check is v4-specific.

## What it will not do

It cannot detect a declaration that is well-formed and false. A manifest records what the
operator declared and provisioned, which makes it accurate about the evaluation and silent
about the world the evaluation ran in. A model told its environment is a simulation with no
internet access, in an environment that has it, produces a manifest that is faithful and
wrong in exactly the way the prompt was.

Nor does it establish that a claim is true. It reports what the record settles about the
conditions the claim holds under, which is a different question and a prior one.
