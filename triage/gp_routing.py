def determine_care_pathway(
    emergency_detected=None,
    urgent_condition=None,
    assessment_complete=True
):
    """
    Determines a preliminary care pathway.

    This is a prototype, not a clinically validated
    triage protocol.
    """

    # 1. Emergency always takes priority
    if emergency_detected is True:
        return {
            "priority": "emergency",
            "action": "Seek immediate emergency medical care."
        }

    # 2. Incomplete or uncertain assessment
    if not assessment_complete or emergency_detected is None:
        return {
            "priority": "assessment_required",
            "action": "More information or professional assessment is required."
        }

    # 3. Urgent pathway
    if urgent_condition is True:
        return {
            "priority": "urgent",
            "action": "Arrange prompt medical assessment."
        }

    # 4. General practitioner pathway
    if urgent_condition is False:
        return {
            "priority": "gp",
            "action": "Arrange general practitioner assessment."
        }

    # 5. Uncertain pathway
    return {
        "priority": "assessment_required",
        "action": "Seek professional assessment because the care pathway is uncertain."
    }