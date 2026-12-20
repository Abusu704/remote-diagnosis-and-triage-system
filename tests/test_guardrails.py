from safety.guardrails import check_safety


def test_approves_safe_response():
    result = check_safety(
        response="Please describe your symptoms.",
    )

    assert result["approved"] is True


def test_blocks_emergency_response():
    result = check_safety(
        response="Please seek medical attention.",
        emergency_detected=True
    )

    assert result["approved"] is False


def test_blocks_diagnosis():
    result = check_safety(
        response="You have malaria.",
        diagnosis_claimed=True
    )

    assert result["approved"] is False


def test_blocks_unapproved_medication_advice():
    result = check_safety(
        response="Take this medication.",
        unapproved_medication_advice=True
    )

    assert result["approved"] is False


def test_blocks_empty_response():
    result = check_safety(response="")

    assert result["approved"] is False