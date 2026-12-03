import { useRef, useState } from "react";
import { transcribe, errorMessage } from "../api";

// Records the patient speaking in Urdu using the browser MediaRecorder API and
// sends the clip to the backend for transcription. The returned text is shown
// in an editable box so the doctor can correct it before it is saved.
//
// Two alternative flows from Section 4.8.1 are handled here. If the microphone
// is denied the doctor is told to use the checkboxes instead, and if
// transcription comes back degraded the recording is simply skipped.
export default function VoiceRecorder({ transcript, onTranscriptChange }) {
  const [recording, setRecording] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  const recorderRef = useRef(null);
  const chunksRef = useRef([]);

  async function startRecording() {
    setNotice("");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];

      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunksRef.current.push(event.data);
      };

      recorder.onstop = async () => {
        // Release the microphone as soon as recording finishes
        stream.getTracks().forEach((track) => track.stop());

        const blob = new Blob(chunksRef.current, { type: recorder.mimeType });
        const extension = recorder.mimeType.includes("ogg") ? "ogg" : "webm";

        setBusy(true);
        try {
          const result = await transcribe(blob, `recording.${extension}`);
          if (result.status === "success" && result.transcript) {
            onTranscriptChange(result.transcript);
          } else {
            setNotice(
              result.detail || "Voice input is not available. Please use the checkboxes."
            );
          }
        } catch (error) {
          setNotice(errorMessage(error));
        } finally {
          setBusy(false);
        }
      };

      recorder.start();
      recorderRef.current = recorder;
      setRecording(true);
    } catch (error) {
      // Microphone denied or no microphone present
      setNotice(
        "Microphone is not available. Please select the symptoms using the checkboxes."
      );
    }
  }

  function stopRecording() {
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
    }
    setRecording(false);
  }

  return (
    <div className="bg-white rounded-lg border border-slate-200 p-4">
      <h2 className="font-semibold text-slate-800 mb-1">Voice input (Urdu)</h2>
      <p className="text-sm text-slate-500 mb-3">
        Ask the patient to describe their symptoms in Urdu.
      </p>

      <div className="flex items-center gap-3 mb-3">
        {!recording ? (
          <button
            onClick={startRecording}
            disabled={busy}
            className="bg-slate-800 text-white text-sm px-4 py-2 rounded hover:bg-slate-700 disabled:opacity-50"
          >
            {busy ? "Transcribing" : "Start recording"}
          </button>
        ) : (
          <button
            onClick={stopRecording}
            className="bg-red-600 text-white text-sm px-4 py-2 rounded hover:bg-red-500"
          >
            Stop recording
          </button>
        )}
        {recording && <span className="text-sm text-red-600">Recording</span>}
      </div>

      {notice && (
        <p className="text-sm text-amber-800 bg-amber-50 rounded px-3 py-2 mb-3">{notice}</p>
      )}

      <textarea
        value={transcript}
        onChange={(event) => onTranscriptChange(event.target.value)}
        rows={3}
        placeholder="The transcript appears here and can be edited"
        className="w-full border border-slate-300 rounded px-3 py-2 text-sm urdu"
      />
    </div>
  );
}
