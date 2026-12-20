from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Literal

# Import project components
from symptom_checker.symptom_service import process_symptoms
from red_flag_detection.red_flags import check_red_flags
from first_aid.first_aid_guide import get_first_aid_guidance
from safety.guardrails import check_safety
from triage.gp_routing import determine_care_pathway
from ai_service.gemini_service import summarize_symptoms


# Create FastAPI application
app = FastAPI(title="AI Triage and Safety Service")


# Configure CORS for frontend communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5500",
        "http://127.0.0.1:5500",
        "http://localhost:3000",
        "http://localhost:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Define patient information model
class PatientRequest(BaseModel):
    age: int = Field(ge=0)
    age_unit: Literal["days", "months", "years"]
    symptoms: list[str] = Field(min_length=1)
    duration: str | None = None
    severity: str | None = None
    condition: str | None = None


# Home endpoint
@app.get("/")
def home():
    return {
        "message": "AI Triage and Safety Service is running!"
    }


# Main triage endpoint
@app.post("/triage")
def triage_patient(patient: PatientRequest):

    # 1. Process patient information
    patient_data = process_symptoms(
        symptoms=patient.symptoms,
        duration=patient.duration,
        severity=patient.severity
    )

    patient_data["age"] = patient.age
    patient_data["age_unit"] = patient.age_unit

    # 2. Generate AI summary using Gemini
    ai_summary = summarize_symptoms(
        symptoms=patient.symptoms,
        duration=patient.duration,
        severity=patient.severity,
        age=patient.age,
        age_unit=patient.age_unit
    )

    # 3. Check emergency warning signs
    red_flag_result = check_red_flags(patient.symptoms)

    emergency_detected = red_flag_result["emergency_detected"]

    # 4. Determine preliminary care pathway
    care_pathway = determine_care_pathway(
        emergency_detected=emergency_detected
    )

    # 5. Retrieve approved first-aid guidance
    first_aid = None

    if patient.condition:
        first_aid = get_first_aid_guidance(patient.condition)

    # 6. Apply basic safety checks
    safety_result = check_safety(
        response="Your information has been processed.",
        emergency_detected=emergency_detected
    )

    # 7. Return combined results
    return {
        "patient_information": patient_data,
        "ai_summary": ai_summary,
        "red_flag_assessment": red_flag_result,
        "care_pathway": care_pathway,
        "first_aid_guidance": first_aid,
        "safety_check": safety_result
    }