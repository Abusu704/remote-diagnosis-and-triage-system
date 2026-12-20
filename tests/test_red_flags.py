from red_flag_detection.red_flags import check_red_flags


def test_detects_emergency_sign():
    symptoms = ["severe chest pain"]

    result = check_red_flags(symptoms)

    assert result["emergency_detected"] is True
    assert "severe chest pain" in result["detected_flags"]


def test_no_emergency_sign():
    symptoms = ["mild headache"]

    result = check_red_flags(symptoms)

    assert result["emergency_detected"] is False
    assert result["detected_flags"] == []


def test_empty_symptoms():
    result = check_red_flags([])

    assert result["status"] == "incomplete"