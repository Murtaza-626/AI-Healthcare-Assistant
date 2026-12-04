import { useState } from "react";
import { uploadReport, errorMessage } from "../api";

// Reads one test out of whatever shape Gemini returned for it
function readRow(item, fallbackName) {
  if (item === null || typeof item !== "object") {
    return { name: String(fallbackName), value: String(item), reference: "" };
  }

  const name = item.test_name || item.name || item.test || String(fallbackName);
  const value = [item.value, item.unit || item.units]
    .filter((part) => part !== undefined && part !== null && part !== "")
    .join(" ");
  const reference =
    item.reference_range || item.reference || item.normal_range || item.range || "";

  return {
    name: String(name),
    value: value !== "" ? String(value) : JSON.stringify(item),
    reference: String(reference),
  };
}

// Gemini does not always answer in the same shape. It may send a plain object
// of name and value pairs, a list of test objects, or that list wrapped inside
// a single key such as { "tests": [ ... ] }. All three are handled here.
function toRows(data) {
  if (!data || typeof data !== "object") return [];

  let items = data;

  if (!Array.isArray(items)) {
    const values = Object.values(items);
    const wrapped = values.length === 1 && Array.isArray(values[0]);
    if (wrapped) items = values[0];
  }

  if (Array.isArray(items)) {
    return items.map((item, index) => readRow(item, `Test ${index + 1}`));
  }

  return Object.entries(items).map(([key, value]) => readRow(value, key));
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
    setRows([...rows, { name: "", value: "", reference: "" }]);
  }

  function removeRow(index) {
    setRows(rows.filter((row, i) => i !== index));
  }

  return (
    <div className="bg-white rounded-lg border border-slate-200 p-4">
      <div className="flex items-baseline justify-between mb-1">
        <h2 className="font-semibold text-slate-800">Lab report</h2>
        {rows.length > 0 && (
          <span className="text-sm text-slate-500">{rows.length} values</span>
        )}
      </div>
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
        <div className="space-y-3 mb-3 max-h-96 overflow-y-auto pr-1">
          {rows.map((row, index) => (
            <div key={index} className="border border-slate-200 rounded p-2">
              {/* The test name gets its own full width line, because names
                  like "Fasting Blood Glucose" do not fit in a narrow box */}
              <div className="flex gap-2 mb-2">
                <input
                  value={row.name}
                  onChange={(event) => updateRow(index, "name", event.target.value)}
                  placeholder="Test name"
                  className="flex-1 min-w-0 border border-slate-300 rounded px-2 py-1 text-sm font-medium"
                />
                <button
                  onClick={() => removeRow(index)}
                  className="text-sm text-slate-400 hover:text-red-600 px-1 shrink-0"
                  title="Remove this row"
                >
                  Remove
                </button>
              </div>
              <div className="flex gap-2">
                <label className="flex-1 min-w-0">
                  <span className="block text-xs text-slate-500 mb-0.5">Value</span>
                  <input
                    value={row.value}
                    onChange={(event) => updateRow(index, "value", event.target.value)}
                    placeholder="13.5 g/dL"
                    className="w-full border border-slate-300 rounded px-2 py-1 text-sm"
                  />
                </label>
                <label className="flex-1 min-w-0">
                  <span className="block text-xs text-slate-500 mb-0.5">Reference range</span>
                  <input
                    value={row.reference || ""}
                    onChange={(event) => updateRow(index, "reference", event.target.value)}
                    placeholder="12.0 to 15.5"
                    className="w-full border border-slate-300 rounded px-2 py-1 text-sm"
                  />
                </label>
              </div>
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
