import { useMemo, useState } from "react";

// Checkbox list built from GET /symptoms, so the order always matches the
// order the model was trained on. This is the intake list of Section 4.8.1.
export default function SymptomPicker({ symptoms, selected, onToggle, onClear }) {
  const [query, setQuery] = useState("");

  const visible = useMemo(() => {
    const text = query.trim().toLowerCase();
    if (!text) return symptoms;
    return symptoms.filter(
      (item) =>
        item.label_en.toLowerCase().includes(text) ||
        item.name.toLowerCase().includes(text) ||
        item.label_ur.includes(text)
    );
  }, [symptoms, query]);

  return (
    <div className="bg-white rounded-lg border border-slate-200 p-4">
      <div className="flex items-center justify-between mb-3">
        <h2 className="font-semibold text-slate-800">Symptoms</h2>
        <span className="text-sm text-slate-500">{selected.length} selected</span>
      </div>

      <div className="flex gap-2 mb-3">
        <input
          type="text"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Search symptoms"
          className="flex-1 border border-slate-300 rounded px-3 py-2 text-sm"
        />
        {selected.length > 0 && (
          <button
            onClick={onClear}
            className="text-sm px-3 py-2 text-slate-600 hover:text-slate-900"
          >
            Clear
          </button>
        )}
      </div>

      <div className="max-h-80 overflow-y-auto divide-y divide-slate-100">
        {visible.map((item) => (
          <label
            key={item.name}
            className="flex items-center gap-3 py-2 cursor-pointer hover:bg-slate-50 px-1"
          >
            <input
              type="checkbox"
              checked={selected.includes(item.name)}
              onChange={() => onToggle(item.name)}
              className="w-4 h-4"
            />
            <span className="text-sm text-slate-800 flex-1">{item.label_en}</span>
            {item.has_urdu && (
              <span className="text-sm text-slate-500 urdu">{item.label_ur}</span>
            )}
          </label>
        ))}
        {visible.length === 0 && (
          <p className="text-sm text-slate-500 py-3">No symptom matches that search.</p>
        )}
      </div>
    </div>
  );
}
