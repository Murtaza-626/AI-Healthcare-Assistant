// All calls to the FastAPI backend live here, so no component builds a URL itself.
import axios from "axios";

const baseURL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export const DOCTOR_ID =
  import.meta.env.VITE_DOCTOR_ID || "11111111-1111-1111-1111-111111111111";

// The cloud calls can take a while, so the timeout is generous
const api = axios.create({ baseURL, timeout: 60000 });

export function getSymptoms() {
  return api.get("/symptoms").then((res) => res.data);
}

export function getHealth() {
  return api.get("/health").then((res) => res.data);
}

export function predict(symptomNames) {
  return api
    .post("/predict", { symptom_names: symptomNames, top_k: 3 })
    .then((res) => res.data);
}

export function transcribe(audioBlob, filename) {
  const form = new FormData();
  form.append("file", audioBlob, filename);
  form.append("language", "ur");
  return api.post("/transcribe", form).then((res) => res.data);
}

export function uploadReport(file) {
  const form = new FormData();
  form.append("file", file);
  return api.post("/upload-report", form).then((res) => res.data);
}

// Lab values and the transcript shape the written reasoning only. The
// prediction itself is made from the symptoms alone.
export function generateSummary(symptomLabels, disease, risk, labResults, transcript, labVerified) {
  return api
    .post("/generate-summary", {
      symptoms: symptomLabels,
      predicted_disease: disease,
      risk_percentage: risk,
      lab_results: labResults || null,
      lab_verified: Boolean(labVerified),
      urdu_transcript: transcript || null,
    })
    .then((res) => res.data);
}

export function saveRecord(record) {
  return api.post("/patient-records", record).then((res) => res.data);
}

export function getRecords() {
  return api.get("/patient-records", { params: { limit: 20 } }).then((res) => res.data);
}

// Turns an axios failure into a short message the doctor can read
export function errorMessage(error) {
  if (error.response && error.response.data && error.response.data.detail) {
    return String(error.response.data.detail);
  }
  if (error.code === "ERR_NETWORK") {
    return "Cannot reach the backend. Check that it is running on port 8000.";
  }
  return error.message || "Something went wrong.";
}
