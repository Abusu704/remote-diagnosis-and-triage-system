def check_red_flags(symptoms):
    """
    Checks patient symptoms against clinically approved
    emergency warning signs.

    This is a prototype structure. Clinical rules must
    be reviewed and approved before real-world use.
    """

    if not symptoms:
        return {
            "emergency_detected": False,
            "status": "incomplete",
            "detected_flags": [],
            "message": "No symptoms were provided. Assessment cannot proceed."
        }

    detected_flags = []

    # Temporary demonstration rules only.
    emergency_signs = [
        "severe difficulty breathing",
        "unconsciousness",
        "severe chest pain"
    ]

    for symptom in symptoms:
        normalized_symptom = symptom.strip().lower()

        if normalized_symptom in emergency_signs:
            detected_flags.append(symptom)

    return {
        "emergency_detected": len(detected_flags) > 0,
        "status": "emergency" if detected_flags else "not_detected",
        "detected_flags": detected_flags,
        "message": (
            "Emergency warning sign detected. Seek immediate emergency assessment."
            if detected_flags
            else "No configured emergency warning sign was detected. This does not rule out an emergency."
        )
    }