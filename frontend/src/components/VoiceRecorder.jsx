import { useRef, useState } from "react";
import { transcribe, errorMessage } from "../api";

// Records the patient speaking in Urdu using the browser MediaRecorder API and
// sends the clip to the backend for transcription. The returned text is shown
// in an editable box so the doctor can correct it before it is saved.
//
// Two alternative flows from Section 4.8.1 are handled here. If the microphone
// is denied the doctor is told to use the checkboxes instead, and if
// transcription comes back degraded the recording is simply skipped.
// Algorithm 5 rejects a clip that is too short or too quiet before it is sent,
// because a speech model can invent text from background noise.
const MIN_SECONDS = 1.5;
const MIN_LOUDNESS = 0.012;

export default function VoiceRecorder({ transcript, onTranscriptChange }) {
  const [recording, setRecording] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  const recorderRef = useRef(null);
  const chunksRef = useRef([]);
  const startedAtRef = useRef(0);
  const loudestRef = useRef(0);
  const audioContextRef = useRef(null);

  // Samples the microphone level while recording and keeps the loudest reading
  function watchLoudness(stream) {
    const context = new (window.AudioContext || window.webkitAudioContext)();
    audioContextRef.current = context;

    const analyser = context.createAnalyser();
    analyser.fftSize = 2048;
    context.createMediaStreamSource(stream).connect(analyser);

    const samples = new Float32Array(analyser.fftSize);
    loudestRef.current = 0;

    function sample() {
      if (context.state === "closed") return;
      analyser.getFloatTimeDomainData(samples);
      let peak = 0;
      for (let i = 0; i < samples.length; i += 1) {
        peak = Math.max(peak, Math.abs(samples[i]));
      }
      loudestRef.current = Math.max(loudestRef.current, peak);
      requestAnimationFrame(sample);
    }
    sample();
  }

  async function startRecording() {
    setNotice("");
    try {
      // Section 5.5 asks for the browser's own noise suppression and echo
      // cancellation, since the clinic is likely to be noisy
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { noiseSuppression: true, echoCancellation: true },
      });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];
      startedAtRef.current = Date.now();
      watchLoudness(stream);

      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) chunksRef.current.push(event.data);
      };

      recorder.onstop = async () => {
        // Release the microphone as soon as recording finishes
        stream.getTracks().forEach((track) => track.stop());

        const seconds = (Date.now() - startedAtRef.current) / 1000;
        const loudest = loudestRef.current;
        if (audioContextRef.current) {
          audioContextRef.current.close();
          audioContextRef.current = null;
        }

        if (seconds < MIN_SECONDS || loudest < MIN_LOUDNESS) {
          setNotice(
            seconds < MIN_SECONDS
              ? "That recording was too short. Please record again and speak for a few seconds."
              : "That recording was too quiet. Please record again, closer to the microphone."
          );
          return;
        }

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
