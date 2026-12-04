"""
services/ocr.py
GeminiOCRService - the multimodal lab report extraction facade of Figure 6.2.

The Gemini SDK is synchronous. Calling it directly inside an async endpoint
blocks the event loop and stalls every other request, so each call is pushed
onto a worker thread and bounded by a timeout. This is what Section 4.3 means
by an asynchronous facade over a high-latency cloud service.
"""
import asyncio
import io
import json

import google.generativeai as genai
from PIL import Image

EXTRACTION_PROMPT = (
    "Extract the medical test names with their numerical values, units and reference "
    "ranges from this laboratory report image. Respond with a single JSON object only."
)

# Longest edge, in pixels, of the image actually sent to Gemini. A phone photo
# of a report can be several thousand pixels wide, and uploading all of it is
# usually the slowest part of the call. Text in a lab report stays easy to read
# at this size, so shrinking costs no accuracy and saves a lot of time.
MAX_IMAGE_EDGE = 1600

# JPEG quality used when the shrunk image is re-encoded
JPEG_QUALITY = 85


def prepare_image(image_bytes: bytes) -> bytes:
    """Shrink an oversized report image before it is sent to Gemini.

    Returns the original bytes unchanged if the image is already small enough
    or cannot be opened, so a failure here never blocks the upload.
    """
    try:
        image = Image.open(io.BytesIO(image_bytes))

        if max(image.size) <= MAX_IMAGE_EDGE:
            return image_bytes

        scale = MAX_IMAGE_EDGE / max(image.size)
        new_size = (max(1, int(image.width * scale)), max(1, int(image.height * scale)))
        image = image.resize(new_size, Image.LANCZOS)

        # JPEG has no alpha channel, so flatten anything that carries one
        if image.mode not in ("RGB", "L"):
            image = image.convert("RGB")

        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=JPEG_QUALITY)
        return buffer.getvalue()
    except Exception:
        return image_bytes


def _strip_code_fence(text: str) -> str:
    """Remove a ```json ... ``` wrapper if the model added one."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]          # drop the opening fence line
        text = text.rsplit("```", 1)[0]         # drop the closing fence
    return text.strip()


class GeminiOCRService:
    """Sends a lab report image to Gemini and returns the extracted values."""

    def __init__(self, settings):
        genai.configure(api_key=settings.GEMINI_API_KEY)
        self.model_name = settings.GEMINI_MODEL
        self._model = genai.GenerativeModel(self.model_name)
        self._timeout = settings.CLOUD_TIMEOUT_SECONDS

    def _extract_sync(self, image_bytes: bytes) -> str:
        """Blocking Gemini call. Always run through asyncio.to_thread."""
        image = Image.open(io.BytesIO(prepare_image(image_bytes)))
        response = self._model.generate_content([EXTRACTION_PROMPT, image])
        return response.text

    async def extract(self, image_bytes: bytes) -> dict:
        """Return the lab values as a dictionary.

        Raises asyncio.TimeoutError past CLOUD_TIMEOUT_SECONDS and
        json.JSONDecodeError when the reply is not valid JSON; the API layer
        maps both onto their own status codes.
        """
        raw_text = await asyncio.wait_for(
            asyncio.to_thread(self._extract_sync, image_bytes),
            timeout=self._timeout,
        )
        return json.loads(_strip_code_fence(raw_text))
