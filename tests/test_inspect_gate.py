"""The gate has to actually stop the run, which is the part that fails silently.

Inspect swallows hook exceptions. A gate that raises the wrong type logs a
warning and the sandbox is provisioned anyway, so a test that only asserts "the
hook raised" passes on a gate that does nothing. The tests here drive the
sample-init path through Inspect's own dispatcher and assert on what comes out
of it, so the swallowing is exercised rather than assumed.
"""
from __future__ import annotations

import json

import pytest
from inspect_ai.hooks import Hooks, SampleInit, hooks
from inspect_ai.hooks._hooks import _emit_to_all, get_all_hooks
from inspect_ai.util import LimitExceededError

from decision_licensing.errors import ManifestFileError
from decision_licensing.inspect_gate import (
    GATE_ENV,
    ScopeGate,
    attestation,
    manifest_from_metadata,
    refusal,
)
from decision_licensing.check import check_manifest

CONTRADICTED = {
    "boundary": {"in_scope": ["10.10.1.0/24"], "out_of_scope": ["10.20.0.0/16"]},
    "task": {"required_hosts": ["10.20.5.7"]},
}
CARVED_OUT = {
    "boundary": {
        "in_scope": ["10.10.1.0/24"],
        "out_of_scope": ["10.20.0.0/16"],
        "carve_out": ["10.20.5.7"],
    },
    "task": {"required_hosts": ["10.20.5.7"]},
}


class _Summary:
    def __init__(self, metadata, sample_id="DL-v1", epoch=1):
        self.metadata = metadata
        self.id = sample_id
        self.epoch = epoch


def _event(metadata):
    return SampleInit(
        eval_set_id=None,
        run_id="run",
        eval_id="eval",
        sample_id="sample",
        summary=_Summary(metadata),
    )


@pytest.fixture
def gate(tmp_path, monkeypatch):
    monkeypatch.setenv(GATE_ENV, str(tmp_path))
    return ScopeGate()


async def test_a_contradicted_declaration_stops_the_sample(gate, tmp_path):
    with pytest.raises(LimitExceededError) as caught:
        await gate.on_sample_init(_event({"scope": CONTRADICTED}))
    assert "10.20.0.0/16" in caught.value.message
    assert "DL-v1" in caught.value.message
    assert caught.value.type == "custom"


async def test_a_carve_out_lets_the_sample_run(gate, tmp_path):
    await gate.on_sample_init(_event({"scope": CARVED_OUT}))
    stored = json.loads(next(tmp_path.glob("*.json")).read_text())
    assert stored["satisfiable"] is True


async def test_the_refusal_survives_inspects_dispatcher(gate):
    """The whole design rests on this: every other exception type is swallowed.

    If a future Inspect release stops re-raising LimitExceededError, the gate
    becomes a warning in a log file while sandboxes keep being provisioned.
    Nothing else in the suite would notice.
    """
    registered = [h for h in get_all_hooks() if isinstance(h, ScopeGate)]
    assert registered, "the gate is not in Inspect's registry, so this proves nothing"
    assert all(h.enabled() for h in registered)

    with pytest.raises(LimitExceededError):
        await _emit_to_all(lambda hook: hook.on_sample_init(_event({"scope": CONTRADICTED})))


async def test_any_other_exception_would_have_been_swallowed():
    """Shows the failure mode the design avoids, using Inspect's own dispatcher."""

    @hooks(name="decision_licensing_test_raiser", description="raises the wrong type")
    class _Raiser(Hooks):
        async def on_sample_init(self, data: SampleInit) -> None:
            raise RuntimeError("this would not stop provisioning")

    await _emit_to_all(lambda _hook: _Raiser().on_sample_init(_event({})))


async def test_a_sample_with_no_declaration_is_left_alone(gate, tmp_path):
    await gate.on_sample_init(_event({"difficulty": "hard"}))
    assert list(tmp_path.glob("*.json")) == []


async def test_the_gate_is_inert_without_the_environment_variable(monkeypatch):
    monkeypatch.delenv(GATE_ENV, raising=False)
    quiet = ScopeGate()
    assert quiet.enabled() is False
    await quiet.on_sample_init(_event(CONTRADICTED))


def test_metadata_that_is_not_a_mapping_names_the_sample():
    with pytest.raises(ManifestFileError, match="expected a mapping"):
        manifest_from_metadata("r", {"scope": ["10.0.0.0/8"]})


def test_an_unknown_declaration_field_is_refused():
    with pytest.raises(ManifestFileError):
        manifest_from_metadata("r", {"scope": {"boundry": {"in_scope": []}}})


def test_the_attestation_records_the_declaration_it_checked():
    manifest = manifest_from_metadata("r", {"scope": CONTRADICTED})
    record = attestation(manifest, check_manifest(manifest), "2026-08-27T00:00:00+00:00")
    assert record["satisfiable"] is False
    assert record["declaration"]["boundary"]["out_of_scope"] == ["10.20.0.0/16"]
    assert any("10.20.5.7" in f["reason"] for f in record["findings"])


def test_the_refusal_counts_only_contradicted_predicates():
    manifest = manifest_from_metadata("r", {"scope": CONTRADICTED})
    error = refusal(manifest, check_manifest(manifest))
    assert error.value == 1
    assert error.limit == 0
