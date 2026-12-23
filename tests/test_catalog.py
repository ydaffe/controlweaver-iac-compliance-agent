import pytest

from compliance_copilot.catalog import load_catalog


@pytest.mark.parametrize("spelling", ["AC-6(1)", "ac-6.1", "AC-06 (01)", " ac-6(1) "])
def test_lookup_accepts_common_spellings(spelling):
    control = load_catalog().get(spelling)
    assert control is not None
    assert control.label == "AC-6(1)"


def test_unknown_controls_return_none():
    assert load_catalog().get("ZZ-99") is None
    assert load_catalog().get("nonsense") is None


def test_parameters_are_filled_in():
    assert all("{{" not in c.statement + c.guidance for c in load_catalog().controls.values())


def test_baselines_are_nested():
    for control in load_catalog().controls.values():
        if "low" in control.baselines:
            assert {"moderate", "high"} <= set(control.baselines), control.id


def test_withdrawn_controls_are_left_out():
    # AC-3(1) was withdrawn and folded into AC-6.
    assert load_catalog().get("AC-3(1)") is None
