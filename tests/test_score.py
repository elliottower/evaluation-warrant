from pathlib import Path

import pytest

from evaluation_warrant import (
    CardFileError,
    Cell,
    Scorecard,
    audit,
    load_scorecard,
    matrix,
    totals,
)
from evaluation_warrant.lattice import DIMENSIONS

EXAMPLES = Path(__file__).resolve().parent.parent / "examples" / "scorecards"
PAPER_CARDS = ["prep", "metr", "polyg", "mythos", "aisi"]


def card(**overrides):
    cells = {d: Cell(declare="D", check="F", verify="U") for d in DIMENSIONS}
    cells.update(overrides.pop("cells", {}))
    fields = {"claim": "c", "short": "C", "claimant": "D", "decision": "D"}
    fields.update(overrides)
    return Scorecard(cells=cells, **fields)


def test_a_failed_declaration_requires_unreachable_cells_below_it():
    bad = card(cells={"referent": Cell(declare="F", check="F", verify="U")})
    problems = audit(bad)
    assert len(problems) == 2
    assert all("expected 'N/R'" in p for p in problems)


def test_unreachable_is_rejected_where_the_declaration_did_not_fail():
    bad = card(cells={"population": Cell(declare="D", check="N/R", verify="U")})
    problems = audit(bad)
    assert len(problems) == 1
    assert "not 'F'" in problems[0]


def test_the_rule_is_enforced_on_verify_as_well_as_check():
    check_only = card(cells={"version": Cell(declare="F", check="N/R", verify="U")})
    verify_only = card(cells={"version": Cell(declare="F", check="F", verify="N/R")})
    assert len(audit(check_only)) == 1
    assert len(audit(verify_only)) == 1


def test_a_license_field_cannot_be_unreachable():
    problems = audit(card(claimant="N/R"))
    assert len(problems) == 1
    assert "claimant" in problems[0]


def test_unknown_status_is_refused_at_the_boundary():
    with pytest.raises(ValueError, match="unknown status"):
        Cell(declare="OK", check="F", verify="U")


def test_a_missing_dimension_is_refused_at_the_boundary():
    with pytest.raises(ValueError, match="missing dimensions"):
        Scorecard(
            claim="c",
            short="C",
            claimant="D",
            decision="D",
            cells={"referent": Cell(declare="D", check="F", verify="U")},
        )


def test_totals_count_every_cell_exactly_once():
    cards = [card(), card(), card()]
    stages = totals(cards)
    assert [stages[s].cells for s in ("declare", "check", "verify")] == [18, 18, 18]
    assert stages["declare"].satisfied == 18
    assert stages["check"].satisfied == 0


def test_shipped_scorecards_hold_together():
    for name in PAPER_CARDS:
        assert audit(load_scorecard(EXAMPLES / f"{name}.yaml")) == []


def test_shipped_scorecards_reproduce_the_published_stage_totals():
    cards = [load_scorecard(EXAMPLES / f"{n}.yaml") for n in PAPER_CARDS]
    stages = totals(cards)
    assert (stages["declare"].cells, stages["declare"].satisfied) == (30, 20)
    assert (stages["check"].cells, stages["check"].satisfied) == (30, 0)
    assert (stages["verify"].cells, stages["verify"].satisfied) == (30, 0)
    assert dict(stages["check"].counts) == {"N/R": 5, "F": 12, "U": 5, "N/A": 2, "PD": 5, "DA": 1}
    assert dict(stages["verify"].counts) == {"N/R": 5, "U": 21, "F": 2, "N/A": 1, "DA": 1}


def test_rendered_matrix_carries_the_recomputed_totals_not_a_written_number():
    cards = [load_scorecard(EXAMPLES / f"{n}.yaml") for n in PAPER_CARDS]
    out = matrix(cards)
    assert r"\textbf{20 of 30}" in out
    assert out.count(r"\textbf{0 of 30}") == 2
    assert "Operating envelope" in out


def test_unreadable_card_names_the_file(tmp_path):
    missing = tmp_path / "absent.yaml"
    with pytest.raises(CardFileError, match="absent.yaml"):
        load_scorecard(missing)


def test_malformed_card_names_the_file_and_the_field(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("claim: c\nshort: C\nclaimant: D\ndecision: D\ncells: {}\n")
    with pytest.raises(CardFileError, match="missing dimensions"):
        load_scorecard(bad)


def test_directory_input_resolves_to_its_yaml_files(tmp_path):
    from evaluation_warrant.cli import resolve

    (tmp_path / "b.yaml").write_text("x")
    (tmp_path / "a.yml").write_text("x")
    (tmp_path / "notes.txt").write_text("x")
    assert [p.name for p in resolve([str(tmp_path)])] == ["a.yml", "b.yaml"]


def test_empty_directory_is_an_error_rather_than_an_empty_pass(tmp_path):
    from evaluation_warrant.cli import resolve
    from evaluation_warrant import EvaluationWarrantError

    with pytest.raises(EvaluationWarrantError, match="no .yaml"):
        resolve([str(tmp_path)])


def test_score_exits_nonzero_when_an_invariant_is_broken(tmp_path):
    from evaluation_warrant.cli import main

    bad = tmp_path / "bad.yaml"
    lines = ["claim: c", "short: C", "claimant: D", "decision: D", "cells:"]
    for dim in DIMENSIONS:
        declare = "F" if dim == "referent" else "D"
        lines += [f"  {dim}:", f"    declare: {declare}", "    check: F", "    verify: U"]
    bad.write_text("\n".join(lines) + "\n")
    assert main(["score", str(bad)]) == 1


def test_score_exits_zero_on_the_shipped_set():
    from evaluation_warrant.cli import main

    assert main(["score", str(EXAMPLES)]) == 0


def test_a_missing_file_is_reported_as_an_error_not_a_crash(tmp_path):
    from evaluation_warrant.cli import main

    assert main(["score", str(tmp_path / "nope.yaml")]) == 2


def test_json_output_carries_the_recomputed_totals(capsys):
    import json

    from evaluation_warrant.cli import main

    assert main(["score", str(EXAMPLES), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["stages"]["declare"]["satisfied"] == 20
    assert payload["stages"]["check"]["satisfied"] == 0
    assert payload["stages"]["verify"]["satisfied"] == 0
    assert len(payload["scorecards"]) == 5
