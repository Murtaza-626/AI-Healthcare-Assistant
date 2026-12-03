"""
backend.py
FastAPI gateway for the AI Healthcare Assistant.

This module is the API layer only. All domain work lives in the service layer
of Figure 6.2 (services/predictor.py, services/ocr.py, services/reasoning.py,
services/transcription.py, services/health.py) and all persistence lives in
models.py and database.py.
"""
import asyncio
import json
import logging
import os
import time
import uuid
from contextlib import asynccontextmanager
from datetime import date, datetime
from typing import Any, Dict, List, Optional

import uvicorn
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session

import models
from config import get_cors_origins, get_settings
from database import get_db
from services.health import HealthService
from services.ocr import GeminiOCRService
from services.predictor import DiseasePredictor
from services.reasoning import GroqReasoningService
from services.transcription import GroqTranscriptionService
from symptom_labels import build_symptom_list

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s %(message)s",
)
logger = logging.getLogger("healthcare-api")

ARTIFACTS_DIR = "artifacts"

# Audio formats a browser MediaRecorder can produce. Some browsers label an
# audio only recording as video/webm, so that type is allowed as well.
ALLOWED_AUDIO_TYPES = {
    "audio/webm": "webm",
    "video/webm": "webm",
    "audio/ogg": "ogg",
    "audio/wav": "wav",
    "audio/wave": "wav",
    "audio/x-wav": "wav",
    "audio/mpeg": "mp3",
    "audio/mp3": "mp3",
    "audio/mp4": "m4a",
    "audio/x-m4a": "m4a",
}

# Smallest clip worth sending to Whisper. A second of compressed speech is
# several kilobytes, so anything under this is a stray tap on the button.
MIN_AUDIO_BYTES = 2048

# Services are built during startup and read by the route handlers below
service_registry: Dict[str, Any] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Validate configuration and build the service layer once, at startup."""
    settings = get_settings()

    predictor = DiseasePredictor(ARTIFACTS_DIR)
    service_registry["predictor"] = predictor
    service_registry["ocr"] = GeminiOCRService(settings)
    service_registry["reasoning"] = GroqReasoningService(settings)
    service_registry["transcription"] = GroqTranscriptionService(settings)
    service_registry["health"] = HealthService(predictor)
    service_registry["audio_max_bytes"] = int(settings.AUDIO_MAX_MB * 1024 * 1024)

    logger.info(
        "Startup complete | features=%d | gemini=%s | groq=%s | whisper=%s | timeout=%.0fs",
        predictor.feature_count,
        service_registry["ocr"].model_name,
        service_registry["reasoning"].model_name,
        service_registry["transcription"].model_name,
        settings.CLOUD_TIMEOUT_SECONDS,
    )
    yield
    service_registry.clear()
    logger.info("Shutdown complete.")


app = FastAPI(
    title="AI Healthcare Assistant API",
    description="Bilingual clinical triage and diagnostic support system.",
    version="0.2.0",
    lifespan=lifespan,
)

# Allows the React frontend to call this API from the browser
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_request_latency(request: Request, call_next):
    """Log method, path, status and duration for the metrics of Section 7.3."""
    started = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - started) * 1000
    logger.info(
        "%s %s -> %d (%.1f ms)",
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
    )
    return response


def _predictor() -> DiseasePredictor:
    return service_registry["predictor"]


def _ocr() -> GeminiOCRService:
    return service_registry["ocr"]


def _reasoning() -> GroqReasoningService:
    return service_registry["reasoning"]


def _transcription() -> GroqTranscriptionService:
    return service_registry["transcription"]


def _health() -> HealthService:
    return service_registry["health"]


class SymptomInput(BaseModel):
    """Accepts either the original binary vector or a list of symptom names."""

    symptoms: Optional[List[int]] = Field(
        default=None, description="Binary vector in trained feature order."
    )
    symptom_names: Optional[List[str]] = Field(
        default=None, description="Symptom names as returned by GET /symptoms."
    )
    top_k: int = Field(default=3, ge=1, le=10, description="How many diseases to return.")

    @model_validator(mode="after")
    def require_one_input(self):
        if self.symptoms is None and not self.symptom_names:
            raise ValueError("Provide either 'symptoms' or 'symptom_names'.")
        return self


class SummaryRequest(BaseModel):
    symptoms: List[str]
    predicted_disease: str
    risk_percentage: float
    # Optional context. These shape the written reasoning only. The prediction
    # itself is made from the symptom vector alone, as Section 9.4 states.
    lab_results: Optional[Dict[str, Any]] = None
    lab_verified: bool = False
    urdu_transcript: Optional[str] = None


class PatientRecordCreate(BaseModel):
    doctor_id: uuid.UUID
    patient_name: str
    patient_dob: date  # parsed from "YYYY-MM-DD", the column is NOT NULL
    patient_gender: Optional[str] = None
    symptoms: List[str]
    predicted_disease: str
    risk_percentage: float
    urdu_audio_transcript: Optional[str] = None
    lab_results: Optional[Dict[str, Any]] = None        # values after the doctor corrected them
    raw_lab_results: Optional[Dict[str, Any]] = None    # exactly what Gemini returned
    lab_verified: bool = False
    clinical_summary: Optional[Dict[str, Any]] = None


@app.get("/health")
async def health_check(db: Session = Depends(get_db)):
    """Readiness report that drives the offline indicator in the frontend."""
    if not service_registry:
        raise HTTPException(status_code=503, detail="Service is still starting.")
    return await _health().report(db)


@app.get("/symptoms")
async def list_symptoms():
    """Return all 132 symptoms in trained feature order with display labels.

    The frontend builds the intake checkboxes of Section 4.8.1 from this, so
    the symptom list and its ordering never have to be duplicated in the UI.
    """
    predictor = _predictor()
    symptoms = build_symptom_list(predictor.feature_names)
    return {
        "count": len(symptoms),
        "urdu_label_count": sum(1 for item in symptoms if item["has_urdu"]),
        "symptoms": symptoms,
    }


@app.post("/predict")
async def predict_disease(payload: SymptomInput):
    """Predict the most likely diseases locally, with no network call.

    Returns a ranked list for the risk bars of Section 4.8.2, and also keeps
    the single disease and risk_percentage fields of the original response so
    existing callers do not break.
    """
    predictor = _predictor()
    try:
        if payload.symptom_names:
            vector = predictor.vector_from_names(payload.symptom_names)
        else:
            vector = payload.symptoms

        predictions = predictor.predict_top_k(vector, k=payload.top_k)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    best = predictions[0]
    return {
        "predictions": predictions,
        "disease": best["disease"],
        "risk_percentage": best["risk_percentage"],
    }


@app.post("/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    language: str = Form("ur"),
):
    """Convert a recorded clip into text using Groq Whisper.

    A timeout or a provider rate limit returns HTTP 200 with status "degraded"
    and an empty transcript rather than an error, so the frontend can quietly
    fall back to the symptom checkboxes. This is the alternative flow for a
    failed recording in Section 4.8.1.
    """
    # Browsers send the codec with the type, for example "audio/webm;codecs=opus",
    # so only the part before the semicolon is compared.
    content_type = (file.content_type or "").split(";")[0].strip().lower()
    extension = ALLOWED_AUDIO_TYPES.get(content_type)

    # Some browsers send no type at all, so fall back to the file name
    if not extension:
        suffix = os.path.splitext(file.filename or "")[1].lstrip(".").lower()
        if suffix in set(ALLOWED_AUDIO_TYPES.values()):
            extension = suffix

    if not extension:
        raise HTTPException(
            status_code=400,
            detail="Unsupported audio type. Record as WebM, OGG, WAV, MP3 or M4A.",
        )

    audio_bytes = await file.read()
    max_bytes = service_registry["audio_max_bytes"]

    if not audio_bytes:
        raise HTTPException(status_code=400, detail="The uploaded audio file is empty.")
    # Algorithm 5 rejects a clip that is too short before spending a cloud call
    # on it. The browser checks the real duration and loudness; this is the
    # backstop for anything that reaches the API another way.
    if len(audio_bytes) < MIN_AUDIO_BYTES:
        return {
            "status": "degraded",
            "transcript": "",
            "language": language,
            "detail": "The recording is too short. Please record again, closer to the microphone.",
        }
    if len(audio_bytes) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Audio file is larger than the {max_bytes // (1024 * 1024)} MB limit.",
        )

    try:
        transcript = await _transcription().transcribe(
            f"recording.{extension}", audio_bytes, language
        )
    except asyncio.TimeoutError:
        logger.warning("Transcription timed out, returning a degraded response.")
        return {
            "status": "degraded",
            "transcript": "",
            "language": language,
            "detail": "Transcription timed out. Please select symptoms manually.",
        }
    except Exception as exc:
        logger.exception("Groq transcription failed")
        return {
            "status": "degraded",
            "transcript": "",
            "language": language,
            "detail": f"Transcription unavailable: {exc}",
        }

    # Whisper returns an empty string when it finds nothing it can read as speech
    if not transcript:
        return {
            "status": "degraded",
            "transcript": "",
            "language": language,
            "detail": "No speech detected. Please record again, closer to the microphone.",
        }

    return {"status": "success", "transcript": transcript, "language": language}


@app.post("/upload-report")
async def upload_report(file: UploadFile = File(...)):
    """Extract test names and values from a lab report image using Gemini."""
    if file.content_type not in ("image/jpeg", "image/png", "image/jpg"):
        raise HTTPException(status_code=400, detail="Invalid file type. Upload a PNG or JPEG image.")

    image_bytes = await file.read()

    try:
        extracted_data = await _ocr().extract(image_bytes)
    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail="Lab report extraction timed out. Please retry.")
    except json.JSONDecodeError:
        raise HTTPException(
            status_code=422,
            detail="Failed to parse lab report. Ensure the image is clear and well-lit.",
        )
    except Exception as exc:
        logger.exception("Gemini OCR failed")
        raise HTTPException(status_code=502, detail=f"OCR processing failed: {exc}")

    return {"status": "success", "data": extracted_data}


@app.post("/generate-summary")
async def generate_summary(payload: SummaryRequest):
    """Produce the English and Urdu clinical summaries using Groq."""
    try:
        summary = await _reasoning().generate_summary(
            payload.symptoms,
            payload.predicted_disease,
            payload.risk_percentage,
            lab_results=payload.lab_results,
            transcript=payload.urdu_transcript,
            lab_verified=payload.lab_verified,
        )
    except asyncio.TimeoutError:
        raise HTTPException(status_code=504, detail="Summary generation timed out. Please retry.")
    except Exception as exc:
        logger.exception("Groq summary generation failed")
        raise HTTPException(status_code=502, detail=f"LLM summary generation failed: {exc}")

    return {"status": "success", "data": summary}


@app.post("/patient-records", status_code=201)
def create_patient_record(payload: PatientRecordCreate, db: Session = Depends(get_db)):
    """Persist one consultation across the five tables of the ER diagram."""
    try:
        # A doctor row must exist to satisfy the foreign key. Real registration
        # and login arrive in Phase 4, until then a placeholder row is seeded.
        doctor = db.query(models.Doctor).filter(models.Doctor.id == payload.doctor_id).first()
        if not doctor:
            doctor = models.Doctor(
                id=payload.doctor_id,
                name="Dr. Default Clinician",
                email=f"doctor_{str(payload.doctor_id)[:8]}@hospital.org",
                password_hash="argon2_hashed_placeholder",
            )
            db.add(doctor)
            db.flush()

        patient = models.Patient(
            doctor_id=payload.doctor_id,
            name=payload.patient_name,
            date_of_birth=payload.patient_dob,
            gender=payload.patient_gender,
        )
        db.add(patient)
        db.flush()

        consultation = models.Consultation(
            patient_id=patient.id,
            symptoms=payload.symptoms,
            urdu_audio_transcript=payload.urdu_audio_transcript,
            english_translation=None,
        )
        db.add(consultation)
        db.flush()

        clinical_summary = payload.clinical_summary or {}
        db.add(
            models.Prediction(
                consultation_id=consultation.id,
                predicted_disease=payload.predicted_disease,
                risk_percentage=payload.risk_percentage,
                llm_clinical_summary=clinical_summary.get("doctor_english_summary"),
                patient_urdu_summary=clinical_summary.get("patient_urdu_summary"),
            )
        )

        if payload.lab_results:
            # Table 4.9 requires the doctor to confirm the values before they
            # are stored, so the time of that confirmation is recorded too.
            db.add(
                models.LabReport(
                    consultation_id=consultation.id,
                    report_image_url=None,
                    raw_ocr_data=payload.raw_lab_results,
                    extracted_ocr_data=payload.lab_results,
                    verified_by_doctor=payload.lab_verified,
                    verified_at=datetime.utcnow() if payload.lab_verified else None,
                )
            )

        db.commit()

        return {
            "status": "success",
            "doctor_id": str(payload.doctor_id),
            "patient_id": str(patient.id),
            "consultation_id": str(consultation.id),
        }

    except Exception as exc:
        db.rollback()
        logger.exception("Database insertion failed")
        raise HTTPException(status_code=500, detail=f"Database insertion failed: {exc}")


@app.get("/patient-records")
def get_patient_records(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Return saved consultations for the doctor dashboard of Section 4.8.2.

    Walks Consultation to Patient and Consultation to Prediction and LabReport.
    The previous implementation queried a non existent models.PatientRecord and
    raised AttributeError on every call, see Figure 7.1.
    """
    consultations = (
        db.query(models.Consultation)
        .order_by(models.Consultation.created_at.desc())
        .offset(skip)
        .limit(limit)
        .all()
    )

    records = []
    for consultation in consultations:
        prediction = consultation.prediction
        lab_report = consultation.lab_reports[0] if consultation.lab_reports else None

        records.append(
            {
                "consultation_id": str(consultation.id),
                "created_at": consultation.created_at,
                "patient_name": consultation.patient.name,
                "patient_gender": consultation.patient.gender,
                "symptoms": consultation.symptoms,
                "urdu_audio_transcript": consultation.urdu_audio_transcript,
                "predicted_disease": prediction.predicted_disease if prediction else None,
                "risk_percentage": float(prediction.risk_percentage) if prediction else None,
                "clinical_summary": prediction.llm_clinical_summary if prediction else None,
                "patient_urdu_summary": prediction.patient_urdu_summary if prediction else None,
                "lab_results": lab_report.extracted_ocr_data if lab_report else None,
                "lab_verified": lab_report.verified_by_doctor if lab_report else None,
            }
        )

    return {"status": "success", "count": len(records), "data": records}


if __name__ == "__main__":
    uvicorn.run("backend:app", host="127.0.0.1", port=8000, reload=True)
