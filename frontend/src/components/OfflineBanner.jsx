// Shows the state of the backend and the two cloud services.
// While the model is up, triage keeps working even if the cloud is down.
export default function OfflineBanner({ health }) {
  if (!health) {
    return (
      <div className="bg-slate-200 text-slate-700 text-sm px-4 py-2">
        Checking system status
      </div>
    );
  }

  const cloudDown = !health.gemini || !health.groq;

  if (!cloudDown && health.database) {
    return (
      <div className="bg-emerald-50 text-emerald-800 text-sm px-4 py-2 flex gap-4">
        <span>All services online</span>
        <span className="text-emerald-600">{health.features} symptoms loaded</span>
      </div>
    );
  }

  return (
    <div className="bg-amber-100 text-amber-900 text-sm px-4 py-2">
      <span className="font-semibold">Working offline. </span>
      Disease prediction still runs locally. Unavailable right now:
      {!health.gemini && <span> lab report reading</span>}
      {!health.gemini && !health.groq && <span>,</span>}
      {!health.groq && <span> clinical summaries and voice input</span>}
      {!health.database && <span>, saving records</span>}.
    </div>
  );
}
