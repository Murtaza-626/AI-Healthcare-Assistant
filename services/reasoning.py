"""
services/reasoning.py
GroqReasoningService - the bilingual clinical reasoning facade of Figure 6.2.

Produces an English clinical summary for the physician and an Urdu summary for
the patient. The Groq client is synchronous, so the call is moved onto a worker
thread and bounded by a timeout, as Section 4.3 requires.
"""
import asyncio
import json

from groq import Groq

SYSTEM_PROMPT = (
    "You are an expert clinical AI assistant. You receive patient symptoms and an ML model "
    "prediction. Your output MUST be a valid JSON object with exactly two keys: "
    "'doctor_english_summary' (a concise 2-sentence clinical reasoning for a physician) and "
    "'patient_urdu_summary' (a simple, empathetic 2-sentence summary written in Urdu script "
    "for the patient)."
)


class GroqReasoningService:
    """Turns a prediction into a bilingual clinical summary."""

    def __init__(self, settings):
        self._client = Groq(api_key=settings.GROQ_API_KEY)
        self.model_name = settings.GROQ_MODEL
        self._timeout = settings.CLOUD_TIMEOUT_SECONDS

    def _summarise_sync(self, symptoms: list[str], disease: str, risk: float) -> str:
        """Blocking Groq call. Always run through asyncio.to_thread."""
        user_prompt = (
            f"Symptoms: {', '.join(symptoms)}\n"
            f"Predicted Disease: {disease}\n"
            f"Risk Probability: {risk}%"
        )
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

    async def generate_summary(self, symptoms: list[str], disease: str, risk: float) -> dict:
        """Return {'doctor_english_summary': ..., 'patient_urdu_summary': ...}.

        Raises asyncio.TimeoutError past CLOUD_TIMEOUT_SECONDS.
        """
        raw_text = await asyncio.wait_for(
            asyncio.to_thread(self._summarise_sync, symptoms, disease, risk),
            timeout=self._timeout,
        )
        return json.loads(raw_text)
