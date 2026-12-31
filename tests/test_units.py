import importlib.util
import json
from pathlib import Path

import pytest
import yaml

from evaluation_warrant import UnitCell, UnitsFileError, load_units, tally
from evaluation_warrant.cli import main
from evaluation_warrant.lattice import DIMENSIONS
from evaluation_warrant.units import Unit, blocked_problems

ROOT = Path(__file__).resolve().parent.parent
UNITS = ROOT / "scorecards" / "v9" / "units.yaml"
TOTALS = ROOT / "scorecards" / "v9" / "totals.json"


def published_totals():
    t = json.loads(TOTALS.read_text())
    t.pop("source")
    return t


def unit(**cells):
    base = {d: {"declare": "S", "check": "U", "verify": "U", "note": "n"} for d in DIMENSIONS}
    for dim, codes in cells.items():
        base[dim].update(codes)
    fields = {k: k for k in ("id", "short", "claim", "claimant", "date", "decision", "source", "destination")}
    return Unit.model_validate({**fields, "cells": base})


def write_units(path, units):
    path.write_text(json.dumps({"units": units}))
    return path


def test_the_package_reproduces_the_papers_totals():
    assert tally(load_units(UNITS)) == published_totals()


def test_the_papers_render_script_reproduces_the_same_totals():
    spec = importlib.util.spec_from_file_location("render_v9", ROOT / "tools" / "render_v9.py")
    render = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(render)
    units = yaml.safe_load(UNITS.read_text())["units"]
    render.validate(units)
    t = render.tally(units)
    t.pop("source")
    assert t == published_totals()


def test_blocked_is_required_below_an_unstated_declaration():
    problems = blocked_problems(unit(referent={"declare": "N", "check": "U", "verify": "A"}))
    assert len(problems) == 2
    assert all("expected 'B'" in p for p in problems)


def test_blocked_is_refused_where_the_declaration_is_stated():
    assert len(blocked_problems(unit(version={"check": "B"}))) == 1
    assert len(blocked_problems(unit(version={"verify": "B"}))) == 1
    assert blocked_problems(unit(version={"declare": "N", "check": "B", "verify": "B"})) == []


def test_unknown_codes_are_refused_at_the_boundary():
    with pytest.raises(ValueError, match="unknown declaration code"):
        UnitCell(declare="D", check="U", verify="U", note="n")
    with pytest.raises(ValueError, match="unknown comparison code"):
        UnitCell(declare="S", check="r*", verify="U", note="n")


def test_a_repeated_unit_id_names_the_file(tmp_path):
    one = unit().model_dump()
    path = write_units(tmp_path / "units.yaml", [one, one])
    with pytest.raises(UnitsFileError, match="repeated unit ids"):
        load_units(path)


def test_a_units_file_that_is_not_a_mapping_is_refused(tmp_path):
    path = tmp_path / "units.yaml"
    path.write_text("- units\n")
    with pytest.raises(UnitsFileError, match="expected a mapping"):
        load_units(path)
    with pytest.raises(UnitsFileError, match="cannot read"):
        load_units(tmp_path / "absent.yaml")


def test_score_prints_the_papers_counts(capsys):
    assert main(["score", str(UNITS)]) == 0
    out = capsys.readouterr().out
    assert "30 cells: 22 stated, 8 partial" in out
    both = next(line for line in out.splitlines() if line.strip().startswith("Both"))
    assert both.split()[1:] == ["60", "22", "0", "4", "5", "11", "2", "5", "33"]


def test_score_json_carries_the_papers_counts(capsys):
    assert main(["score", str(UNITS), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["comparisons"]["documented"] == 22
    assert payload["comparisons"]["unobservable"] == 33
    assert payload["absent_by_unit"]["iasr"] == 5
    assert all(p == [] for p in payload["problems"].values())


def test_score_exits_nonzero_when_the_blocking_rule_is_broken(tmp_path, capsys):
    bad = unit(population={"declare": "N"}).model_dump()
    assert main(["score", str(write_units(tmp_path / "units.yaml", [bad]))]) == 1
    assert "expected 'B'" in capsys.readouterr().out


def test_the_papers_file_is_not_scored_together_with_scorecards(capsys):
    assert main(["score", str(UNITS), str(ROOT / "examples" / "scorecards" / "aisi.yaml")]) == 2
    assert "on its own" in capsys.readouterr().out


def test_executable_blocked_and_inapplicable_cells_are_counted_and_shown(tmp_path, capsys):
    u = unit(
        referent={"declare": "N", "check": "B", "verify": "B"},
        population={"check": "x+", "verify": "NA"},
    )
    t = tally([u])["comparisons"]
    assert (t["documented"], t["documented_executable"], t["outcome_held"]) == (1, 1, 1)
    assert (t["blocked"], t["not_applicable"], t["unobservable"]) == (2, 1, 8)
    assert main(["score", str(write_units(tmp_path / "units.yaml", [u.model_dump()]))]) == 0
    lines = capsys.readouterr().out.splitlines()
    header = next(line for line in lines if line.strip().startswith("Comparison"))
    assert header.split()[-2:] == ["Blocked", "N/A"]
    both = next(line for line in lines if line.strip().startswith("Both"))
    assert both.split()[-2:] == ["2", "1"]
