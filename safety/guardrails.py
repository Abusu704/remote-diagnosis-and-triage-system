def check_safety(
    response,
    emergency_detected=False,
    diagnosis_claimed=False,
    unapproved_medication_advice=False
):
    """
    Applies basic safety checks to an AI-generated response.
    """

    if emergency_detected:
        return {
            "approved": False,
            "message": "Emergency warning detected. Escalate immediately."
        }

    if diagnosis_claimed or unapproved_medication_advice:
        return {
            "approved": False,
            "message": "Response rejected because it violates safety rules."
        }

    if not response or not response.strip():
        return {
            "approved": False,
            "message": "Empty response rejected."
        }

    return {
        "approved": True,
        "response": response
    }