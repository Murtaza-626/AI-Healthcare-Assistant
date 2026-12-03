"""
services/transcription.py
GroqTranscriptionService, the Urdu speech to text facade.

This is item 2 of the FYP 2 plan and the feature Section 4.2 describes: audio
captured in the browser by the MediaRecorder API is sent here and routed to
Groq Whisper, which returns the Urdu text the doctor can then edit.

The Groq client is synchronous, so the call is moved onto a worker thread and
bounded by a timeout, the same asynchronous facade used by the other services.
"""
import asyncio

from groq import Groq


class GroqTranscriptionService:
    """Converts a recorded audio clip into Urdu text."""

    def __init__(self, settings):
        self._client = Groq(api_key=settings.GROQ_API_KEY)
        self.model_name = settings.GROQ_WHISPER_MODEL
        self._timeout = settings.CLOUD_TIMEOUT_SECONDS

    def _transcribe_sync(self, filename: str, audio_bytes: bytes, language: str) -> str:
        """Blocking Groq call. Always run this through asyncio.to_thread."""
        result = self._client.audio.transcriptions.create(
            file=(filename, audio_bytes),
            model=self.model_name,
            language=language,
            response_format="json",
        )
        return (result.text or "").strip()

    async def transcribe(self, filename: str, audio_bytes: bytes, language: str = "ur") -> str:
        """Return the transcribed text.

        Raises asyncio.TimeoutError once CLOUD_TIMEOUT_SECONDS passes. The API
        layer turns that into a degraded response so the doctor can fall back
        to the symptom checkboxes instead of being blocked.
        """
        return await asyncio.wait_for(
            asyncio.to_thread(self._transcribe_sync, filename, audio_bytes, language),
            timeout=self._timeout,
        )
