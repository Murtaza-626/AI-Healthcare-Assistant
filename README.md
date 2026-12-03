# AI Healthcare Assistant

An AI-powered healthcare application that predicts possible diseases from patient symptoms, extracts information from laboratory reports, generates clinical summaries in English and Urdu, and stores patient consultation records.

**Note:** This project is developed for educational and research purposes. It is not a substitute for professional medical diagnosis or advice.

## Features

### 1. Disease Prediction

* Predicts possible diseases based on patient symptoms.
* Returns a prediction percentage.
* Uses a trained XGBoost classification model.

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
│   └── reasoning.py
├── backend.py
├── config.py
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

### 1. Predict a Disease

**`POST /predict`**

Predicts a possible disease from symptom values.

Example request:

```json
{
  "symptoms": [1, 0, 1, 0, 1]
}
```

Example response:

```json
{
  "disease": "Example Disease",
  "risk_percentage": 87.45
}
```

### 2. Upload a Laboratory Report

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

### 3. Generate Clinical Summaries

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

### 4. Create a Patient Record

**`POST /patient-records`**

Saves patient information, symptoms, consultation details, predictions, laboratory results, and clinical summaries.

### 5. Retrieve Patient Records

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

**6. Start the server**

```bash
python backend.py
```

Open the interactive API documentation at `http://127.0.0.1:8000/docs`.

> Retraining the model is optional — the trained artifacts are committed. To
> retrain, place `Training.csv` and `Testing.csv` in the project root and run
> `python model_training.py`. The CSV files are excluded by `.gitignore`.

## Disclaimer

Disease predictions and AI-generated summaries are for educational and research purposes only. They must not be treated as confirmed diagnoses or used as a substitute for professional medical judgment.
