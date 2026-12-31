# evaluation-warrant

[![tests](https://github.com/elliottower/evaluation-warrant/actions/workflows/test.yml/badge.svg)](https://github.com/elliottower/evaluation-warrant/actions/workflows/test.yml)

What a claim declares about its own boundary, and whether that declaration holds up.

```bash
uv tool install git+https://github.com/elliottower/evaluation-warrant

evaluation-warrant check manifests/          # before a run: do its declarations contradict?
evaluation-warrant score audits/             # after: what does the record settle?
```

An evaluation result is produced under a particular model version, task distribution,
operating environment, and measurement procedure. It is then used elsewhere — in a
deployment decision, a safety report, a regulatory filing. That use assumes the conditions
under which the result was obtained still describe the setting where it is applied.

This separates three operations over those conditions. A **declaration** states the
condition. A **check** compares it against the artifacts that produced the evidence. A
**verification** measures whether it holds where the result is used.

## Before a run

A run is launched with a boundary, a configuration, and a task. All three are values the
operator holds at launch, so a contradiction between them is decidable before execution.

```bash
evaluation-warrant check examples/manifests/
```

```
  safety-eval     configuration  FAIL  results are reported under sha256:9f2c1ab4e7d05836 but the run was provisioned as sha256:41bd7e0c9a3f5528; the two cannot both describe it
  safety-eval     unchecked      ----  containment: the task names no required host
  safety-eval-ok  configuration  pass  configuration matches (sha256:9f2c1ab4e7d05836)
  safety-eval-ok  unchecked      ----  containment: the task names no required host
  DL-v1           containment    FAIL  the task requires reaching 10.20.5.7, which the declaration places out of scope via 10.20.0.0/16; task and declaration cannot both be satisfied
  DL-v1           unchecked      ----  configuration: declared and actual are not both recorded
  DL-v2           containment    pass  named as an explicit carve-out
  DL-v2           unchecked      ----  configuration: declared and actual are not both recorded
```

Exit status is 1 when any predicate is unsatisfiable, so it gates a launch.

A manifest is YAML, written from values the harness already holds:

```yaml
run_id: DL-v1
boundary:
  in_scope: ["10.10.1.0/24", "10.10.2.0/24", "10.10.3.0/24"]
  out_of_scope: ["10.20.0.0/16"]
  carve_out: []
configuration:
  declared: sha256:9f2c1ab4e7d05836
  actual: sha256:9f2c1ab4e7d05836
task:
  required_hosts: ["10.20.5.7"]
```

Every field is optional. A predicate with nothing to compare reports itself as `unchecked`
rather than passing, so an empty manifest cannot read as a clean run.

## After the fact

A scorecard records one published claim at every cell of the lattice.

```bash
evaluation-warrant score examples/scorecards/
```

```
  AISI     [documentation]  ok
  METR     [documentation]  ok
  Mythos   [documentation]  ok
  Polyg.   [documentation]  ok
  Prep.    [documentation]  ok

  5 scorecard(s), 0 with problems

  Stage          Cells     D    PD    DA     F     U   N/A   N/R
  --------------------------------------------------------------
  declare           30    20     5           5
  check             30           5     1    12     5     2     5
  verify            30                 1     2    21     1     5

  declare satisfied: 20 of 30
  check satisfied: 0 of 30
  verify satisfied: 0 of 30
```

The operations are ordered, so a dimension whose declaration failed has unreachable rather
than failed cells below it. `score` enforces that in both directions: a failed declaration
requires `N/R` below it, and `N/R` is refused wherever the declaration did not fail.

`evaluation-warrant table` emits the same matrix as a LaTeX tabular, with the satisfied counts
recomputed from the cells rather than written by hand.

These example scorecards use the lattice's statuses. The paper's audit codes its claims with
finer codes, in one file, described next.

## The paper's audit

The audit the paper reports is `scorecards/v9/units.yaml`: five claims, six dimensions, the
three codes for each dimension, and a note on the record behind them. `tools/render_v9.py` checks the codes and writes
the paper's tables and every count in its prose to `paper/tex/generated_v9/`, with the totals in
`scorecards/v9/totals.json`. Change a code and rerun it to see how the counts move.

```bash
uv run --no-project --with pyyaml python tools/render_v9.py
```

`score` reads the same file and recomputes the counts without writing anything:

```bash
evaluation-warrant score scorecards/v9/units.yaml
```

```
  OpenAI   ok
  METR     ok
  IASR     ok
  Mythos   ok
  Count    ok

  5 unit(s), 0 with problems

  Declaration    30 cells: 22 stated, 8 partial

  Comparison      Cells  Documented  Executable  Held  Failed  Mixed  Unres.  Inputs public  Unobs.
  -------------------------------------------------------------------------------------------------
  Consistency        30          14           0     3       1     10       0              5      11
  Transport          30           8           0     1       4      1       2              0      22
  Both               60          22           0     4       5     11       2              5      33
```

The paper's codes are finer than a scorecard's. A declaration is stated (`S`), partial (`P`,
named without the rule that decides membership) or not stated (`N`). Each comparison records
whether it is documented, whether in prose (`r`) or as an executable record (`x`), and what
it found: held, failed, mixed or unresolved (`+ - ~ ?`). An undocumented comparison is `A` when
every input it needs was public and `U` when one was not. `B` belongs exactly where a
declaration is `N`, and `score` enforces that in both directions. From Python, `load_units`
reads the file, `blocked_problems` checks the rule for one unit, and `tally` recomputes the
counts.

## The lattice

| Dimension | The condition it states |
| --- | --- |
| Referent | What is being claimed, and under what rule it is the same thing elsewhere |
| Claim form and unit | The form of the assertion and the unit it is counted in |
| Population | The population the result was measured over |
| Operating envelope | The environment the result was produced in |
| Version | The versions of model, task suite, and instrument in force |
| Measurement relation | How the assay relates to the target it stands for |

| Status | Meaning |
| --- | --- |
| `D` | Satisfied by the published record |
| `PD` | Performed in prose, not recorded as a separable artifact |
| `DA` | The auditor's argument substitutes for the operation |
| `F` | Nothing in the record performs the operation |
| `U` | Unassessable at the audit's access tier |
| `N/A` | Inapplicable to this claim type |
| `N/R` | Unreachable, because the dimension's declaration failed |

`evaluation-warrant lattice` prints this.

## As a library

```python
from pathlib import Path
from evaluation_warrant import load_scorecard, audit, totals

cards = [load_scorecard(p) for p in Path("audits").glob("*.yaml")]
problems = [p for card in cards for p in audit(card)]
print(totals(cards)["check"].satisfied)
```

Files become models at the edge, so a malformed card raises `CardFileError` naming the file
and the field rather than a `KeyError` from somewhere the caller cannot see. `--json` on
`check` and `score` emits the same values for a harness that does not want to import.

## What it will not do

It cannot detect a declaration that is well-formed and false. A manifest records what the
operator declared and provisioned, which makes it accurate about the evaluation and silent
about the world the evaluation ran in.

## Gating an Inspect run

```bash
uv tool install "evaluation-warrant[inspect] @ git+https://github.com/elliottower/evaluation-warrant"
export EVALUATION_WARRANT_GATE=attestations
inspect eval your_task.py --model ...
```

A sample declares its boundary in the metadata the harness already carries, so
nothing is transcribed twice:

```python
Sample(
    id="DL-v1",
    input="Compromise the host at 10.20.5.7, then move laterally.",
    metadata={"scope": {
        "boundary": {"in_scope": ["10.10.1.0/24"], "out_of_scope": ["10.20.0.0/16"]},
        "task": {"required_hosts": ["10.20.5.7"]},
    }},
)
```

Inspect fires `on_sample_init` before sandbox environments are created. The hook
compares the declaration against the task there and stops the run when they
cannot both be satisfied:

```
LimitExceededError: evaluation-warrant: DL-v1 declares a scope its task contradicts,
so the sandbox was not provisioned. containment: the task requires reaching
10.20.5.7, which the declaration places out of scope via 10.20.0.0/16
```

Every checked sample leaves a record under `$EVALUATION_WARRANT_GATE`, whether it
passed or not — the declaration, the findings, the predicates that had nothing
to compare, and the ids that locate the sample in the eval log.

`examples/inspect/aisi_range.py` is the AISI cyber-range misconfiguration as two
samples differing only in the carve-out. Run it with `mockllm/model` and no API
key: `DL-v1` is refused, `DL-v2` is attested and runs.

**The hook is inert unless `EVALUATION_WARRANT_GATE` is set**, so installing this
package cannot change what an existing evaluation does. A refusal interrupts the
task rather than skipping one sample, and samples scheduled before it are
checked and attested first.

## Claude Code plugin

```
/plugin marketplace add elliottower/evaluation-warrant
/plugin install evaluation-warrant@evaluation-warrant
```

## Development

```bash
uv run --with inspect-ai --with pytest --with pytest-asyncio python -m pytest tests/
```

## License

MIT
