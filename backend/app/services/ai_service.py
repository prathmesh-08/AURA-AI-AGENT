
from google import genai

from app.core.config import GEMINI_API_KEY, GEMINI_MODEL


# Initialize Gemini client
client = genai.Client(api_key=GEMINI_API_KEY)


def generate_ai_response(history: list[dict]) -> str:
    """
    Send conversation history to Gemini
    and return the AI-generated response.
    """

    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=history
    )

    answer = response.text

    if not answer:
        raise ValueError("Gemini returned an empty response.")

    return answer
