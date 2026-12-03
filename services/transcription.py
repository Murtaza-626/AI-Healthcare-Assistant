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
import re

from groq import Groq

# Sentence ends in Urdu and in English. Used to split the transcript before
# looking for repeated sentences.
SENTENCE_END = re.compile(r"(?<=[۔؟?!.])\s+")

# A phrase has to appear at least this many times in a row before it is treated
# as a Whisper loop rather than the patient genuinely repeating themselves.
REPEAT_LIMIT = 3

# Longest phrase, in words, that is checked for repetition.
MAX_PHRASE_WORDS = 8


def _collapse_repeats(items: list, limit: int = REPEAT_LIMIT) -> list:
    """Keep one copy of any item repeated limit times or more in a row."""
    result = []
    index = 0
    while index < len(items):
        run = 1
        while index + run < len(items) and items[index + run] == items[index]:
            run += 1
        result.extend([items[index]] if run >= limit else items[index:index + run])
        index += run
    return result


def _collapse_phrase_repeats(words: list[str]) -> list[str]:
    """Remove phrases repeated several times in a row, longest phrase first."""
    for size in range(MAX_PHRASE_WORDS, 0, -1):
        result = []
        index = 0
        while index < len(words):
            phrase = words[index:index + size]
            if len(phrase) < size:
                result.extend(words[index:])
                break
            run = 1
            end = index + size
            while words[end:end + size] == phrase:
                run += 1
                end += size
            result.extend(phrase if run >= REPEAT_LIMIT else words[index:end])
            index = end
        words = result
    return words


def remove_repeats(text: str) -> str:
    """Strip the loops Whisper sometimes produces.

    Section 5.5 notes that removing repeated text cut the live word error rate
    from 32 percent to 16.2 percent in the study this project builds on. Both a
    whole repeated sentence and a repeated phrase inside one are handled. A
    phrase repeated only twice is left alone, because people do repeat
    themselves and deleting real speech from a medical record is worse than
    leaving a duplicate in.
    """
    text = " ".join(text.split())
    if not text:
        return ""

    sentences = _collapse_repeats([s.strip() for s in SENTENCE_END.split(text) if s.strip()])
    cleaned = " ".join(sentences)

    return " ".join(_collapse_phrase_repeats(cleaned.split()))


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
        """Return the transcribed text with any repeated phrases removed.

        Raises asyncio.TimeoutError once CLOUD_TIMEOUT_SECONDS passes. The API
        layer turns that into a degraded response so the doctor can fall back
        to the symptom checkboxes instead of being blocked.
        """
        text = await asyncio.wait_for(
            asyncio.to_thread(self._transcribe_sync, filename, audio_bytes, language),
            timeout=self._timeout,
        )
        return remove_repeats(text)
