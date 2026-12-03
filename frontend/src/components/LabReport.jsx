import { useState } from "react";
import { uploadReport, errorMessage } from "../api";

// Gemini returns the lab values as free form JSON, so each entry is flattened
// into a name and a value the doctor can edit.
function toRows(data) {
  if (!data || typeof data !== "object") return [];

  const entries = Array.isArray(data) ? data.map((item, i) => [i, item]) : Object.entries(data);
  const rows = [];

  entries.forEach(([key, value]) => {
    if (value === null || typeof value !== "object") {
      rows.push({ name: String(key), value: String(value) });
      return;
    }
    // Some replies nest the value, for example { "Hemoglobin": { "value": 13.5 } }
    const name = value.test_name || value.name || String(key);
    const parts = [value.value, value.unit].filter((part) => part !== undefined && part !== null);
    rows.push({
      name: String(name),
      value: parts.length ? parts.join(" ") : JSON.stringify(value),
    });
  });

  return rows;
}

// Section 6.6.1 and Table 4.9 require the doctor to check and correct the
// extracted values before they are saved. An unreadable image is the
// alternative flow, so rows can also be typed in by hand.
export default function LabReport({ rows, onRowsChange, verified, onVerifiedChange, onRawChange }) {
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  // Any change to the values withdraws the doctor's confirmation
  function setRows(next) {
    onRowsChange(next);
    onVerifiedChange(false);
  }

  async function handleFile(event) {
    const file = event.target.files[0];
    if (!file) return;

    setBusy(true);
    setNotice("");
    try {
      const result = await uploadReport(file);
      const extracted = toRows(result.data);
      if (extracted.length === 0) {
        setNotice("Nothing could be read from this image. You can type the values below.");
      }
      // Keep what Gemini returned so the corrections can be compared against it
      onRawChange(result.data || null);
      setRows(extracted);
    } catch (error) {
      setNotice(`${errorMessage(error)} You can type the values below instead.`);
    } finally {
      setBusy(false);
      // Reset so the same file can be picked again after a failure
      event.target.value = "";
    }
  }

  function updateRow(index, field, value) {
    setRows(rows.map((row, i) => (i === index ? { ...row, [field]: value } : row)));
  }

  function addRow() {
    setRows([...rows, { name: "", value: "" }]);
  }

  function removeRow(index) {
    setRows(rows.filter((row, i) => i !== index));
  }

  return (
    <div className="bg-white rounded-lg border border-slate-200 p-4">
      <h2 className="font-semibold text-slate-800 mb-1">Lab report</h2>
      <p className="text-sm text-slate-500 mb-3">
        Upload a photo of the report, then check the values before saving.
      </p>

      <input
        type="file"
        accept="image/png,image/jpeg"
        onChange={handleFile}
        disabled={busy}
        className="text-sm mb-3"
      />
      {busy && <p className="text-sm text-slate-600 mb-2">Reading the report</p>}
      {notice && (
        <p className="text-sm text-amber-800 bg-amber-50 rounded px-3 py-2 mb-3">{notice}</p>
      )}

      {rows.length > 0 && (
        <div className="space-y-2 mb-3">
          {rows.map((row, index) => (
            <div key={index} className="flex gap-2">
              <input
                value={row.name}
                onChange={(event) => updateRow(index, "name", event.target.value)}
                placeholder="Test name"
                className="flex-1 border border-slate-300 rounded px-2 py-1 text-sm"
              />
              <input
                value={row.value}
                onChange={(event) => updateRow(index, "value", event.target.value)}
                placeholder="Value"
                className="w-32 border border-slate-300 rounded px-2 py-1 text-sm"
              />
              <button
                onClick={() => removeRow(index)}
                className="text-sm text-slate-400 hover:text-red-600 px-2"
                title="Remove this row"
              >
                Remove
              </button>
            </div>
          ))}
        </div>
      )}

      <button onClick={addRow} className="text-sm text-slate-700 hover:text-slate-900">
        Add a value manually
      </button>

      {rows.length > 0 && (
        <label className="flex items-start gap-2 mt-4 pt-3 border-t border-slate-200 cursor-pointer">
          <input
            type="checkbox"
            checked={verified}
            onChange={(event) => onVerifiedChange(event.target.checked)}
            className="w-4 h-4 mt-0.5"
          />
          <span className="text-sm text-slate-700">
            I have checked these values against the report.
            <span className="block text-slate-500">
              Required before the consultation can be saved. Editing a value clears this.
            </span>
          </span>
        </label>
      )}
    </div>
  );
}
