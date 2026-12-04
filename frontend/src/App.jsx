import { useEffect, useState } from "react";
import {
  DOCTOR_ID,
  errorMessage,
  generateSummary,
  getHealth,
  getSymptoms,
  predict,
  saveRecord,
} from "./api";
import LabReport from "./components/LabReport";
import OfflineBanner from "./components/OfflineBanner";
import Records from "./components/Records";
import Results from "./components/Results";
import SymptomPicker from "./components/SymptomPicker";
import VoiceRecorder from "./components/VoiceRecorder";

// How often the offline indicator refreshes, in milliseconds
const HEALTH_POLL_MS = 10000;

export default function App() {
  const [tab, setTab] = useState("intake");

  const [symptoms, setSymptoms] = useState([]);
  const [selected, setSelected] = useState([]);
  const [transcript, setTranscript] = useState("");
  const [labRows, setLabRows] = useState([]);
  const [labVerified, setLabVerified] = useState(false);
  const [rawLabData, setRawLabData] = useState(null);

  const [patient, setPatient] = useState({ name: "", dob: "", gender: "" });

  const [predictions, setPredictions] = useState([]);
  const [summary, setSummary] = useState(null);

  const [health, setHealth] = useState(null);
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState(null);

  // Load the symptom list once, in the order the model was trained on
  useEffect(() => {
    getSymptoms()
      .then((data) => setSymptoms(data.symptoms))
      .catch((error) =>
        setMessage({ type: "error", text: `Could not load symptoms. ${errorMessage(error)}` })
      );
  }, []);

  // Poll the health endpoint so the banner reflects a dropped connection
  useEffect(() => {
    let active = true;

    function check() {
      getHealth()
        .then((data) => active && setHealth(data))
        .catch(() => active && setHealth({ model: true, database: false, gemini: false, groq: false, features: 0 }));
    }

    check();
    const timer = setInterval(check, HEALTH_POLL_MS);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);

  function toggleSymptom(name) {
    setSelected((current) =>
      current.includes(name) ? current.filter((item) => item !== name) : [...current, name]
    );
  }

  // Readable labels, used for the summary prompt and for the saved record
  function selectedLabels() {
    return selected.map((name) => {
      const match = symptoms.find((item) => item.name === name);
      return match ? match.label_en : name;
    });
  }

  // The reference range is kept with the value so the clinical summary can say
  // which results fall outside their normal range
  function labResultsObject() {
    const result = {};
    labRows.forEach((row) => {
      if (!row.name.trim()) return;
      const reference = (row.reference || "").trim();
      result[row.name.trim()] = reference
        ? `${row.value} (reference ${reference})`
        : row.value;
    });
    return Object.keys(result).length > 0 ? result : null;
  }

  async function handlePredict() {
    if (selected.length === 0) {
      setMessage({ type: "error", text: "Select at least one symptom first." });
      return;
    }

    setBusy("predict");
    setMessage(null);
    setSummary(null);
    try {
      const result = await predict(selected);
      setPredictions(result.predictions);
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setBusy("");
    }
  }

  async function handleSummary() {
    if (predictions.length === 0) return;

    setBusy("summary");
    setMessage(null);
    try {
      const top = predictions[0];
      const result = await generateSummary(
        selectedLabels(),
        top.disease,
        top.risk_percentage,
        labResultsObject(),
        transcript,
        labVerified
      );
      setSummary(result.data);
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setBusy("");
    }
  }

  async function handleSave() {
    if (predictions.length === 0) {
      setMessage({ type: "error", text: "Run a prediction before saving." });
      return;
    }
    if (!patient.name.trim() || !patient.dob) {
      setMessage({ type: "error", text: "Patient name and date of birth are required." });
      return;
    }
    // Table 4.9 makes the doctor's confirmation mandatory before lab values are stored
    if (labResultsObject() && !labVerified) {
      setMessage({
        type: "error",
        text: "Please check the lab values and tick the confirmation box before saving.",
      });
      return;
    }

    setBusy("save");
    setMessage(null);
    try {
      const top = predictions[0];
      await saveRecord({
        doctor_id: DOCTOR_ID,
        patient_name: patient.name.trim(),
        patient_dob: patient.dob,
        patient_gender: patient.gender || null,
        symptoms: selectedLabels(),
        predicted_disease: top.disease,
        risk_percentage: top.risk_percentage,
        urdu_audio_transcript: transcript || null,
        lab_results: labResultsObject(),
        raw_lab_results: rawLabData,
        lab_verified: labVerified,
        clinical_summary: summary,
      });
      setMessage({ type: "success", text: "Consultation saved." });
    } catch (error) {
      setMessage({ type: "error", text: errorMessage(error) });
    } finally {
      setBusy("");
    }
  }

  function handleReset() {
    setSelected([]);
    setTranscript("");
    setLabRows([]);
    setLabVerified(false);
    setRawLabData(null);
    setPredictions([]);
    setSummary(null);
    setPatient({ name: "", dob: "", gender: "" });
    setMessage(null);
  }

  return (
    <div className="min-h-screen bg-slate-100">
      <header className="bg-slate-900 text-white px-6 py-4">
        <h1 className="text-lg font-semibold">AI Healthcare Assistant</h1>
        <p className="text-sm text-slate-300">
          Bilingual clinical triage and diagnostic support
        </p>
      </header>

      <OfflineBanner health={health} />

      <nav className="bg-white border-b border-slate-200 px-6 flex gap-6">
        <button
          onClick={() => setTab("intake")}
          className={`py-3 text-sm ${
            tab === "intake"
              ? "border-b-2 border-slate-900 text-slate-900 font-medium"
              : "text-slate-500"
          }`}
        >
          New consultation
        </button>
        <button
          onClick={() => setTab("records")}
          className={`py-3 text-sm ${
            tab === "records"
              ? "border-b-2 border-slate-900 text-slate-900 font-medium"
              : "text-slate-500"
          }`}
        >
          Saved consultations
        </button>
      </nav>

      <main className="p-6 max-w-6xl mx-auto">
        {message && (
          <div
            className={`mb-4 text-sm rounded px-4 py-2 ${
              message.type === "error"
                ? "bg-red-50 text-red-800"
                : "bg-emerald-50 text-emerald-800"
            }`}
          >
            {message.text}
          </div>
        )}

        {tab === "records" ? (
          <Records />
        ) : (
          <div className="grid gap-4 lg:grid-cols-2">
            <div className="space-y-4">
              <div className="bg-white rounded-lg border border-slate-200 p-4">
                <h2 className="font-semibold text-slate-800 mb-3">Patient</h2>
                <div className="grid gap-3 sm:grid-cols-3">
                  <input
                    value={patient.name}
                    onChange={(event) => setPatient({ ...patient, name: event.target.value })}
                    placeholder="Full name"
                    className="border border-slate-300 rounded px-3 py-2 text-sm sm:col-span-2"
                  />
                  <select
                    value={patient.gender}
                    onChange={(event) => setPatient({ ...patient, gender: event.target.value })}
                    className="border border-slate-300 rounded px-3 py-2 text-sm"
                  >
                    <option value="">Gender</option>
                    <option value="Male">Male</option>
                    <option value="Female">Female</option>
                    <option value="Other">Other</option>
                  </select>
                  <label className="text-sm text-slate-600 sm:col-span-3">
                    Date of birth
                    <input
                      type="date"
                      value={patient.dob}
                      onChange={(event) => setPatient({ ...patient, dob: event.target.value })}
                      className="mt-1 block border border-slate-300 rounded px-3 py-2 text-sm"
                    />
                  </label>
                </div>
              </div>

              <VoiceRecorder transcript={transcript} onTranscriptChange={setTranscript} />

              <SymptomPicker
                symptoms={symptoms}
                selected={selected}
                onToggle={toggleSymptom}
                onClear={() => setSelected([])}
              />

              <LabReport
                rows={labRows}
                onRowsChange={setLabRows}
                verified={labVerified}
                onVerifiedChange={setLabVerified}
                onRawChange={setRawLabData}
              />
            </div>

            <div className="space-y-4">
              <div className="bg-white rounded-lg border border-slate-200 p-4 flex flex-wrap gap-3">
                <button
                  onClick={handlePredict}
                  disabled={busy !== ""}
                  className="bg-slate-900 text-white text-sm px-4 py-2 rounded hover:bg-slate-700 disabled:opacity-50"
                >
                  {busy === "predict" ? "Predicting" : "Predict"}
                </button>
                <button
                  onClick={handleSummary}
                  disabled={busy !== "" || predictions.length === 0}
                  className="bg-white border border-slate-300 text-slate-800 text-sm px-4 py-2 rounded hover:bg-slate-50 disabled:opacity-50"
                >
                  {busy === "summary" ? "Generating" : "Generate summary"}
                </button>
                <button
                  onClick={handleSave}
                  disabled={busy !== "" || predictions.length === 0}
                  className="bg-emerald-700 text-white text-sm px-4 py-2 rounded hover:bg-emerald-600 disabled:opacity-50"
                >
                  {busy === "save" ? "Saving" : "Save consultation"}
                </button>
                <button
                  onClick={handleReset}
                  disabled={busy !== ""}
                  className="text-sm px-3 py-2 text-slate-600 hover:text-slate-900 disabled:opacity-50"
                >
                  Reset
                </button>
              </div>

              <Results predictions={predictions} summary={summary} />
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
