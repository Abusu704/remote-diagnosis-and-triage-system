def process_symptoms(symptoms, duration=None, severity=None):
    """
    Receives and organizes patient symptom information.
    """

    patient_data = {
        "symptoms": symptoms,
        "duration": duration,
        "severity": severity
    }

    return patient_data