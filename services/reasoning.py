"""
services/reasoning.py
GroqReasoningService, the bilingual clinical reasoning facade of Figure 6.2.

Produces an English clinical summary for the physician and an Urdu summary for
the patient. The laboratory values and the patient's own words are passed in
alongside the prediction, so the reasoning reflects them. They still play no
part in the statistical prediction itself, which reads only the symptom vector.

The Groq client is synchronous, so the call is moved onto a worker thread and
bounded by a timeout, as Section 4.3 requires.
"""
import asyncio
import json

from groq import Groq

SYSTEM_PROMPT = (
    "You are an expert clinical AI assistant. You receive patient symptoms and a machine "
    "learning prediction, and sometimes laboratory values and the patient's own description "
    "of their condition in Urdu. Use the laboratory values to support or question the "
    "prediction, naming any value that falls outside its normal reference range. If the "
    "symptoms, the laboratory values and the patient's description do not agree with each "
    "other, say so explicitly and name which of them disagrees, rather than reporting only "
    "the prediction. If the laboratory values are marked unverified, say that they still "
    "need the doctor's confirmation. If the risk probability is low, say the prediction is "
    "weak and suggest what else should be considered. Your output MUST be a valid JSON "
    "object with exactly two keys: 'doctor_english_summary' (a concise 2-sentence clinical "
    "reasoning for a physician) and 'patient_urdu_summary' (a simple, empathetic 2-sentence "
    "summary written in Urdu script for the patient)."
)

def build_prompt(symptoms, disease, risk, lab_results=None, transcript=None, lab_verified=False):
    """Assemble the user message. Lab values and transcript are optional."""
    lines = [
        f"Symptoms: {', '.join(symptoms)}",
        f"Predicted Disease: {disease}",
        f"Risk Probability: {risk}%",
    ]

    if lab_results:
        values = "; ".join(f"{name}: {value}" for name, value in lab_results.items())
        status = "verified by the doctor" if lab_verified else "not yet verified"
        lines.append(f"Laboratory values ({status}): {values}")

    if transcript:
        lines.append(f"Patient's own description in Urdu: {transcript}")

    return "\n".join(lines)


class GroqReasoningService:
    """Turns a prediction into a bilingual clinical summary."""

    def __init__(self, settings):
        self._client = Groq(api_key=settings.GROQ_API_KEY)
        self.model_name = settings.GROQ_MODEL
        self._timeout = settings.CLOUD_TIMEOUT_SECONDS

    def _summarise_sync(self, user_prompt: str) -> str:
        """Blocking Groq call. Always run this through asyncio.to_thread."""
        completion = self._client.chat.completions.create(
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            model=self.model_name,
            response_format={"type": "json_object"},  # guarantees parseable JSON
            temperature=0.3,                          # factual, not creative
        )
        return completion.choices[0].message.content

    async def generate_summary(
        self,
        symptoms: list[str],
        disease: str,
        risk: float,
        lab_results: dict | None = None,
        transcript: str | None = None,
        lab_verified: bool = False,
    ) -> dict:
        """Return {'doctor_english_summary': ..., 'patient_urdu_summary': ...}.

        Raises asyncio.TimeoutError past CLOUD_TIMEOUT_SECONDS.
        """
        user_prompt = build_prompt(symptoms, disease, risk, lab_results, transcript, lab_verified)

        raw_text = await asyncio.wait_for(
            asyncio.to_thread(self._summarise_sync, user_prompt),
            timeout=self._timeout,
        )
        return json.loads(raw_text)
