"""Optional Gemini AI assistant for generating message variations when requested."""

import os
from typing import Optional
from dotenv import load_dotenv

load_dotenv()


def is_ai_configured() -> bool:
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


def generate_message_variation(
    base_message: str,
    brand_name: str,
    business_category: str = "",
    audience_name: str = "",
    tone: str = "professional and warm",
) -> str:
    """Generates an optional variation of the user's message using Gemini.
    Raises RuntimeError with a clear message if API key or SDK is unavailable.
    """
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured in .env.")

    if not base_message.strip():
        raise RuntimeError("Please write a base message first before requesting AI variations.")

    prompt = (
        "You are assisting a user with a WhatsApp business outreach message.\n"
        f"Brand: {brand_name}\n"
        f"Business Category: {business_category or 'General'}\n"
        f"Target Audience: {audience_name or 'Business prospects'}\n"
        f"Requested Tone: {tone}\n\n"
        "Rewrite the user's message below into a natural, concise WhatsApp variation. "
        "Preserve any {{name}}, {{business_name}}, {{city}}, {{category}}, or {{brand_name}} placeholders exactly as written. "
        "Return ONLY the message text with no quotes or commentary.\n\n"
        f"Original message:\n{base_message}"
    )

    try:
        from google import genai
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        text = (response.text or "").strip()
        if not text:
            raise RuntimeError("Gemini returned an empty response.")
        return text
    except ImportError:
        import google.generativeai as genai_legacy
        genai_legacy.configure(api_key=api_key)
        model = genai_legacy.GenerativeModel("gemini-1.5-flash")
        response = model.generate_content(prompt)
        text = (getattr(response, "text", "") or "").strip()
        if not text:
            raise RuntimeError("Gemini returned an empty response.")
        return text
