// Right hand panel of the dashboard in Section 4.8.2. Shows the three most
// likely diseases as risk bars, then the English summary for the doctor and
// the Urdu summary for the patient.
export default function Results({ predictions, summary }) {
  if (predictions.length === 0) {
    return (
      <div className="bg-white rounded-lg border border-slate-200 p-4">
        <h2 className="font-semibold text-slate-800 mb-1">Prediction</h2>
        <p className="text-sm text-slate-500">
          Select the symptoms and press Predict to see the result.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-lg border border-slate-200 p-4">
        <h2 className="font-semibold text-slate-800 mb-3">Most likely diseases</h2>

        {predictions.map((item, index) => (
          <div key={item.disease} className="mb-3">
            <div className="flex justify-between text-sm mb-1">
              <span className={index === 0 ? "font-semibold text-slate-900" : "text-slate-700"}>
                {item.disease}
              </span>
              <span className="text-slate-600">{item.risk_percentage}%</span>
            </div>
            <div className="w-full bg-slate-200 rounded h-2">
              <div
                className={`h-2 rounded ${index === 0 ? "bg-slate-800" : "bg-slate-400"}`}
                style={{ width: `${Math.max(item.risk_percentage, 1)}%` }}
              />
            </div>
          </div>
        ))}

        <p className="text-xs text-slate-500 mt-3">
          Predicted locally by the trained model. This is decision support, not a diagnosis.
        </p>
      </div>

      {summary && (
        <div className="bg-white rounded-lg border border-slate-200 p-4 space-y-4">
          <div>
            <h3 className="text-sm font-semibold text-slate-800 mb-1">
              Clinical summary for the doctor
            </h3>
            <p className="text-sm text-slate-700">{summary.doctor_english_summary}</p>
          </div>
          <div>
            <h3 className="text-sm font-semibold text-slate-800 mb-1">
              Summary for the patient
            </h3>
            <p className="text-sm text-slate-700 urdu">{summary.patient_urdu_summary}</p>
          </div>
        </div>
      )}
    </div>
  );
}
