import { useEffect, useState } from "react";
import { getRecords, errorMessage } from "../api";

// Saved consultation history, read back from PostgreSQL through
// GET /patient-records.
export default function Records() {
  const [records, setRecords] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  async function load() {
    setLoading(true);
    setError("");
    try {
      const result = await getRecords();
      setRecords(result.data);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  return (
    <div className="bg-white rounded-lg border border-slate-200 p-4">
      <div className="flex items-center justify-between mb-3">
        <h2 className="font-semibold text-slate-800">Saved consultations</h2>
        <button onClick={load} className="text-sm text-slate-600 hover:text-slate-900">
          Refresh
        </button>
      </div>

      {loading && <p className="text-sm text-slate-500">Loading</p>}
      {error && <p className="text-sm text-red-700 bg-red-50 rounded px-3 py-2">{error}</p>}
      {!loading && !error && records.length === 0 && (
        <p className="text-sm text-slate-500">No consultations saved yet.</p>
      )}

      <div className="space-y-3">
        {records.map((record) => (
          <div key={record.consultation_id} className="border border-slate-200 rounded p-3">
            <div className="flex justify-between mb-1">
              <span className="font-medium text-slate-900">{record.patient_name}</span>
              <span className="text-sm text-slate-500">
                {new Date(record.created_at).toLocaleString()}
              </span>
            </div>

            <p className="text-sm text-slate-700">
              {record.predicted_disease}
              {record.risk_percentage !== null && (
                <span className="text-slate-500"> at {record.risk_percentage}%</span>
              )}
            </p>

            {record.symptoms && record.symptoms.length > 0 && (
              <p className="text-sm text-slate-500 mt-1">
                Symptoms: {record.symptoms.join(", ")}
              </p>
            )}

            {record.urdu_audio_transcript && (
              <p className="text-sm text-slate-600 mt-1 urdu">{record.urdu_audio_transcript}</p>
            )}

            {record.lab_results && (
              <p className="text-sm text-slate-500 mt-1">
                Lab values: {Object.keys(record.lab_results).length} recorded
                {record.lab_verified ? ", verified by the doctor" : ", not verified"}
              </p>
            )}

            {record.clinical_summary && (
              <p className="text-sm text-slate-600 mt-1">{record.clinical_summary}</p>
            )}

            {record.patient_urdu_summary && (
              <p className="text-sm text-slate-600 mt-1 urdu">{record.patient_urdu_summary}</p>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
