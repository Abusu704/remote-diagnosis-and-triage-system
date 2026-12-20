from symptom_checker.symptom_service import process_symptoms


def test_process_symptoms():
    result = process_symptoms(
        symptoms=["headache", "dizziness"],
        duration="2 hours",
        severity="moderate"
    )

    assert result["symptoms"] == ["headache", "dizziness"]
    assert result["duration"] == "2 hours"
    assert result["severity"] == "moderate"