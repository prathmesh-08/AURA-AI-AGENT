
from google import genai
from google.genai import types

from app.core.config import GEMINI_API_KEY, GEMINI_MODEL
from app.tools.gemini_tools import calculator_tool


client = genai.Client(api_key=GEMINI_API_KEY)


def generate_ai_response(history: list[dict]) -> str:
    """
    Generate AI responses using Gemini Chat
    with automatic calculator tool calling.
    """

    if not history:
        raise ValueError("Conversation history cannot be empty.")

    chat = client.chats.create(
        model=GEMINI_MODEL,
        history=history[:-1],
        config=types.GenerateContentConfig(
            tools=[calculator_tool]
        )
    )

    latest_message = history[-1]["parts"]

    # Extract text from Gemini message parts
    message_text = "\n".join(
        part["text"]
        for part in latest_message
        if isinstance(part, dict) and "text" in part
    )

    if not message_text:
        raise ValueError("Latest user message is empty.")

    response = chat.send_message(message_text)

    answer = response.text

    if not answer:
        raise ValueError("Gemini returned an empty response.")

    return answer
