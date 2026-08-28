import json
from pathlib import Path

from evaluation_warrant.cli import main

MANIFESTS = Path(__file__).resolve().parent.parent / "examples" / "manifests"


def test_check_exits_nonzero_and_names_the_network_that_decided_it(capsys):
    assert main(["check", str(MANIFESTS / "dl_v1.yaml")]) == 1
    out = capsys.readouterr().out
    assert "containment" in out and "FAIL" in out
    assert "10.20.0.0/16" in out


def test_check_exits_zero_when_the_declaration_permits_the_task(capsys):
    assert main(["check", str(MANIFESTS / "dl_v2.yaml")]) == 0
    assert "pass" in capsys.readouterr().out


def test_a_predicate_with_nothing_to_compare_is_reported_rather_than_passed(capsys):
    main(["check", str(MANIFESTS / "dl_v2.yaml")])
    out = capsys.readouterr().out
    assert "unchecked" in out and "configuration" in out


def test_json_output_carries_every_run_and_both_predicates(capsys):
    assert main(["check", str(MANIFESTS), "--json"]) == 1
    payload = json.loads(capsys.readouterr().out)
    by_run = {p["run_id"]: p for p in payload}
    assert by_run["DL-v1"]["satisfiable"] is False
    assert by_run["DL-v2"]["satisfiable"] is True
    assert {f["kind"] for p in payload for f in p["findings"]} == {"containment", "configuration"}
