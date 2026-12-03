# AI Healthcare Assistant

An AI-powered healthcare application that predicts possible diseases from patient symptoms, extracts information from laboratory reports, generates clinical summaries in English and Urdu, and stores patient consultation records.

**Note:** This project is developed for educational and research purposes. It is not a substitute for professional medical diagnosis or advice.

## Features

### 1. Disease Prediction

* Predicts the three most likely diseases based on patient symptoms.
* Returns a risk percentage for each one.
* Uses a trained XGBoost classification model that runs locally, so triage
  keeps working without an internet connection.

### 1b. Urdu Voice Input

* Accepts an audio clip recorded in the browser.
* Uses Groq Whisper to transcribe spoken Urdu into editable text.
* Falls back to manual symptom selection if transcription is unavailable.

### 2. Laboratory Report Analysis

* Accepts laboratory report images in PNG, JPG, and JPEG formats.
* Uses Google Gemini API to extract test names, values, and units.
* Returns extracted information as structured data.

### 3. AI Clinical Summaries

* Uses Groq API to generate clinical summaries.
* Provides an English summary for doctors.
* Provides a simple Urdu explanation for patients.

### 4. Patient Record Management

* Stores doctor and patient information.
* Saves consultation details, symptoms, predictions, laboratory results, and clinical summaries.
* Retrieves previously saved patient records.

## Technology Stack

| Category         | Technologies                                 |
| ---------------- | -------------------------------------------- |
| Backend          | Python, FastAPI, Uvicorn, Pydantic           |
| Machine Learning | XGBoost, Scikit-learn, NumPy, Pandas, Joblib |
| AI Services      | Google Gemini API, Groq API                  |
| Database         | PostgreSQL, SQLAlchemy, JSONB                |
| Image Processing | Pillow                                       |

## Project Structure (Implemented Yet)

```text
AI-Healthcare-Assistant/
├── artifacts/
│   ├── disease_model.pkl
│   ├── label_encoder.pkl
│   └── symptom_features.json
├── services/
│   ├── __init__.py
│   ├── predictor.py
│   ├── ocr.py
│   ├── reasoning.py
│   ├── transcription.py
│   └── health.py
├── backend.py
├── config.py
├── symptom_labels.py
├── database.py
├── init_db.py
├── model_training.py
├── model_training.ipynb
├── models.py
├── report.py
├── prototype.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

### Main Files

| File                     | Description                                              |
| ------------------------ | -------------------------------------------------------- |
| `backend.py`             | FastAPI application and API endpoints (API layer only)   |
| `config.py`              | Settings loaded and validated from environment variables |
| `services/predictor.py`  | `DiseasePredictor` — offline, in-process ML inference     |
| `services/ocr.py`        | `GeminiOCRService` — lab report extraction facade         |
| `services/reasoning.py`  | `GroqReasoningService` — bilingual clinical summaries     |
| `services/transcription.py` | `GroqTranscriptionService` — Urdu speech to text      |
| `services/health.py`     | `HealthService` — readiness behind the offline indicator  |
| `symptom_labels.py`      | English and Urdu display labels for the 132 symptoms     |
| `database.py`            | Database connection and session management               |
| `models.py`              | SQLAlchemy database models                               |
| `init_db.py`             | Database table initialization                            |
| `model_training.py`      | Trains and saves the disease prediction model            |
| `model_training.ipynb`   | Notebook for model training                              |
| `report.py`              | Generates a sample laboratory report                     |
| `artifacts/`             | Stores trained model files and symptom configuration     |

The cloud services are wrapped behind an asynchronous facade: both the Gemini
and Groq SDKs are synchronous, so every external call is dispatched to a worker
thread with a timeout. This keeps the event loop free and lets local disease
prediction keep working while the cloud services are slow or unreachable.

## API Endpoints

### 1. List Symptoms

**`GET /symptoms`**

Returns all 132 symptoms in trained feature order, with English and Urdu
labels. The frontend builds the intake checkboxes from this, so the symptom
list is never duplicated in the UI. Symptoms without an Urdu term fall back to
their English label.

Example response:

```json
{
  "count": 132,
  "urdu_label_count": 99,
  "symptoms": [
    { "index": 0, "name": "itching", "label_en": "Itching", "label_ur": "خارش", "has_urdu": true }
  ]
}
```

### 2. Predict a Disease

**`POST /predict`**

Predicts the most likely diseases from symptoms. Accepts either a list of
symptom names, which is what the frontend sends, or the original binary vector.
Both forms give identical results.

Example request:

```json
{
  "symptom_names": ["high_fever", "chills", "vomiting", "nausea"],
  "top_k": 3
}
```

Example response:

```json
{
  "predictions": [
    { "disease": "Typhoid", "risk_percentage": 97.18 },
    { "disease": "Gastroenteritis", "risk_percentage": 0.38 },
    { "disease": "Allergy", "risk_percentage": 0.31 }
  ],
  "disease": "Typhoid",
  "risk_percentage": 97.18
}
```

The `disease` and `risk_percentage` fields repeat the top result so that
earlier callers keep working.

### 3. Transcribe Urdu Audio

**`POST /transcribe`**

Converts a recorded clip into text using Groq Whisper. Send the audio as
multipart form data, optionally with a `language` field that defaults to `ur`.
Accepts WebM, OGG, WAV, MP3 and M4A up to `AUDIO_MAX_MB`.

If the provider times out or is unreachable the endpoint still answers with
HTTP 200 and `"status": "degraded"` plus an empty transcript, so the doctor can
fall back to the symptom checkboxes instead of being blocked.

Example response:

```json
{
  "status": "success",
  "transcript": "مجھے تیز بخار اور سر درد ہے",
  "language": "ur"
}
```

### 4. Health Check

**`GET /health`**

Reports whether the database, the local model and the two cloud services are
reachable. The frontend polls this to decide whether to show the offline
banner. Disease prediction keeps working while `model` is true, even when both
cloud services are down.

Example response:

```json
{
  "status": "ok",
  "model": true,
  "database": true,
  "gemini": true,
  "groq": true,
  "offline_mode": false,
  "features": 132
}
```

### 5. Upload a Laboratory Report

**`POST /upload-report`**

Uploads a laboratory report image and extracts medical test information.

Supported formats: PNG, JPG, JPEG.

Example response:

```json
{
  "status": "success",
  "data": {
    "Hemoglobin": "13.5 g/dL",
    "Glucose": "110 mg/dL"
  }
}
```

### 6. Generate Clinical Summaries

**`POST /generate-summary`**

Generates English and Urdu summaries from patient symptoms and prediction information.

Example request:

```json
{
  "symptoms": ["fever", "headache", "body pain"],
  "predicted_disease": "Flu",
  "risk_percentage": 82.5
}
```

### 7. Create a Patient Record

**`POST /patient-records`**

Saves patient information, symptoms, consultation details, predictions, laboratory results, and clinical summaries.

### 8. Retrieve Patient Records

**`GET /patient-records`**

Retrieves saved patient consultation records.

Optional query parameters:

* `skip`: Number of records to skip.
* `limit`: Maximum number of records to return.

Example:

```http
GET /patient-records?skip=0&limit=20
```

## Requirements

* Python 3.13.5 or newer
* PostgreSQL
* Git
* Google Gemini API key
* Groq API key

## Setup and Usage

**1. Clone the repository**

```bash
git clone https://github.com/Murtaza-626/AI-Healthcare-Assistant.git
cd AI-Healthcare-Assistant
```

**2. Create and activate a virtual environment**

```bash
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # macOS / Linux
```

**3. Install the dependencies**

```bash
pip install -r requirements.txt
```

**4. Configure the environment**

Copy `.env.example` to `.env` and fill in your own values:

```bash
copy .env.example .env       # Windows
cp .env.example .env         # macOS / Linux
```

`DATABASE_URL`, `GEMINI_API_KEY` and `GROQ_API_KEY` are required. The server
refuses to start with a clear message if any of them is missing.

**5. Create the database tables**

Create an empty PostgreSQL database matching `DATABASE_URL`, then run:

```bash
python init_db.py
```

If the database already exists from an earlier version, add the new columns
instead. This is safe to run more than once:

```bash
python migrate_db.py
```

**6. Start the server**

```bash
python backend.py
```

Open the interactive API documentation at `http://127.0.0.1:8000/docs`.

**7. Start the frontend**

Leave the backend running and open a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. The frontend needs Node.js 18 or newer. It talks
to `http://127.0.0.1:8000` by default; copy `frontend/.env.example` to
`frontend/.env` only if you need to change that address.

Voice recording needs microphone permission, which the browser asks for the
first time you press Start recording. Browsers only allow the microphone on
`localhost` or over HTTPS, so use `localhost` rather than a LAN address.

> Retraining the model is optional — the trained artifacts are committed. To
> retrain, place `Training.csv` and `Testing.csv` in the project root and run
> `python model_training.py`. The CSV files are excluded by `.gitignore`.

## Disclaimer

Disease predictions and AI-generated summaries are for educational and research purposes only. They must not be treated as confirmed diagnoses or used as a substitute for professional medical judgment.
