from triage.gp_routing import determine_care_pathway


def test_emergency_routing():
    result = determine_care_pathway(
        emergency_detected=True
    )

    assert result["priority"] == "emergency"


def test_urgent_routing():
    result = determine_care_pathway(
        emergency_detected=False,
        urgent_condition=True
    )

    assert result["priority"] == "urgent"


def test_gp_routing():
    result = determine_care_pathway(
        emergency_detected=False,
        urgent_condition=False
    )

    assert result["priority"] == "gp"


def test_emergency_takes_priority():
    result = determine_care_pathway(
        emergency_detected=True,
        urgent_condition=True,
        assessment_complete=False
    )

    assert result["priority"] == "emergency"


def test_uncertain_assessment():
    result = determine_care_pathway(
        emergency_detected=None
    )

    assert result["priority"] == "assessment_required"