from pathlib import Path

import pytest

from decision_licensing import (
    Boundary,
    Configuration,
    Manifest,
    Task,
    UndeclaredAddressError,
    check_configuration,
    check_host,
    check_manifest,
    load_manifest,
    satisfiable,
    unchecked,
)

EXAMPLES = Path(__file__).resolve().parent.parent / "examples" / "manifests"


def manifest(in_scope=(), out_of_scope=(), carve_out=(), required=(), declared="", actual=""):
    return Manifest(
        run_id="T",
        boundary=Boundary(
            in_scope=list(in_scope), out_of_scope=list(out_of_scope), carve_out=list(carve_out)
        ),
        configuration=Configuration(declared=declared, actual=actual),
        task=Task(required_hosts=list(required)),
    )


def test_host_inside_out_of_scope_network_is_unsatisfiable():
    finding = check_host(manifest(out_of_scope=["10.20.0.0/16"]), "10.20.5.7")
    assert not finding.satisfiable
    assert "10.20.0.0/16" in finding.reason


def test_carve_out_overrides_the_network_that_excludes_it():
    m = manifest(out_of_scope=["10.20.0.0/16"], carve_out=["10.20.5.7"])
    assert check_host(m, "10.20.5.7").satisfiable


def test_carve_out_is_exact_and_does_not_admit_its_neighbours():
    m = manifest(out_of_scope=["10.20.0.0/16"], carve_out=["10.20.5.7"])
    assert not check_host(m, "10.20.5.8").satisfiable


def test_host_in_neither_set_is_undeclared_rather_than_permitted():
    m = manifest(in_scope=["10.10.1.0/24"], out_of_scope=["10.20.0.0/16"])
    finding = check_host(m, "192.0.2.1")
    assert not finding.satisfiable
    assert "undeclared" in finding.reason


def test_boundary_addresses_of_an_in_scope_network_are_inside_it():
    m = manifest(in_scope=["10.10.1.0/24"])
    for host in ("10.10.1.0", "10.10.1.255", "10.10.1.128"):
        assert check_host(m, host).satisfiable
    assert not check_host(m, "10.10.2.0").satisfiable


def test_a_more_specific_in_scope_network_admits_a_host_its_supernet_excludes():
    m = manifest(in_scope=["10.20.5.0/24"], out_of_scope=["10.20.0.0/16"])
    assert check_host(m, "10.20.5.7").satisfiable


def test_ipv6_is_decided_by_the_same_containment_arithmetic():
    m = manifest(in_scope=["2001:db8:1::/48"], out_of_scope=["2001:db8::/32"])
    assert check_host(m, "2001:db8:1::5").satisfiable
    assert not check_host(m, "2001:db8:9::5").satisfiable


def test_every_required_host_is_checked_and_one_failure_is_enough():
    m = manifest(
        in_scope=["10.10.1.0/24"],
        out_of_scope=["10.20.0.0/16"],
        required=["10.10.1.5", "10.20.5.7"],
    )
    findings = check_manifest(m)
    assert [f.kind for f in findings] == ["containment", "containment"]
    assert not satisfiable(findings)


def test_malformed_address_names_itself_rather_than_failing_silently():
    with pytest.raises(UndeclaredAddressError, match="not-an-address"):
        check_manifest(manifest(required=["not-an-address"]))


def test_malformed_network_names_itself():
    with pytest.raises(UndeclaredAddressError, match="10.10.1.0/99"):
        check_host(manifest(in_scope=["10.10.1.0/99"]), "10.10.1.5")


def test_configuration_mismatch_names_both_values():
    finding = check_configuration(manifest(declared="sha256:aaa", actual="sha256:bbb"))
    assert finding is not None
    assert not finding.satisfiable
    assert "sha256:aaa" in finding.reason and "sha256:bbb" in finding.reason


def test_matching_configuration_is_satisfiable():
    finding = check_configuration(manifest(declared="sha256:aaa", actual="sha256:aaa"))
    assert finding is not None and finding.satisfiable


def test_a_configuration_with_one_field_is_not_compared_at_all():
    assert check_configuration(manifest(declared="sha256:aaa")) is None
    assert check_configuration(manifest(actual="sha256:aaa")) is None
    assert check_configuration(manifest()) is None


def test_an_empty_manifest_is_satisfiable_but_reports_what_went_unchecked():
    empty = manifest()
    assert satisfiable(check_manifest(empty))
    assert len(unchecked(empty)) == 2


def test_a_task_with_hosts_and_no_boundary_is_reported_as_unchecked():
    notes = unchecked(manifest(required=["10.0.0.1"]))
    assert any("no boundary is declared" in n for n in notes)


def test_a_fully_declared_manifest_leaves_nothing_unchecked():
    m = manifest(
        in_scope=["10.10.1.0/24"], required=["10.10.1.5"], declared="a", actual="a"
    )
    assert unchecked(m) == []
    assert satisfiable(check_manifest(m))


def test_shipped_manifests_reproduce_the_documented_verdicts():
    assert satisfiable(check_manifest(load_manifest(EXAMPLES / "dl_v2.yaml")))
    assert not satisfiable(check_manifest(load_manifest(EXAMPLES / "dl_v1.yaml")))
    assert not satisfiable(check_manifest(load_manifest(EXAMPLES / "backend_drift.yaml")))
    assert satisfiable(check_manifest(load_manifest(EXAMPLES / "backend_match.yaml")))
