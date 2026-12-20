# First-aid guidance approved by the clinical team.
# Add guidance only after it has been verified by a qualified reviewer.

approved_guidance = {}


def get_first_aid_guidance(condition):
    """
    Retrieves approved first-aid guidance for a condition.
    """

    guidance = approved_guidance.get(condition.lower())

    if guidance is None:
        return {
            "available": False,
            "message": "No approved first-aid guidance is available."
        }

    return {
        "available": True,
        "guidance": guidance
    }