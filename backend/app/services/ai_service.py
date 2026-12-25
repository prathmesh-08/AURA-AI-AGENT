import time

from google import genai
from google.genai import types

from app.core.config import GEMINI_API_KEY, GEMINI_MODEL

from app.tools.gemini_tools import (
    calculator,
    text_analyzer,
    get_latest_emails,
    search_emails,
    get_email_details,
)


client = genai.Client(api_key=GEMINI_API_KEY)

MAX_RETRIES = 3


# All tools available to AURA's Gemini agent
AURA_TOOLS = [
    calculator,
    text_analyzer,
    get_latest_emails,
    search_emails,
    get_email_details,
]


def generate_gemini_response(contents: list) -> dict:
    """Generate a response or request tool execution."""

    if not contents:
        raise ValueError("Conversation contents cannot be empty.")

    for attempt in range(MAX_RETRIES):
        try:
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=contents,
                config=types.GenerateContentConfig(
                    tools=AURA_TOOLS,
                    automatic_function_calling=(
                        types.AutomaticFunctionCallingConfig(
                            disable=True
                        )
                    ),
                ),
            )

            if not response.candidates:
                raise ValueError(
                    "Gemini returned no response candidates."
                )

            model_content = response.candidates[0].content

            if model_content is None:
                raise ValueError(
                    "Gemini returned empty content."
                )

            tool_calls = []

            for part in model_content.parts or []:

                if part.function_call:
                    function_call = part.function_call

                    tool_calls.append({
                        "name": function_call.name,
                        "arguments": dict(
                            function_call.args or {}
                        ),
                    })

            return {
                "model_content": model_content,
                "tool_calls": tool_calls,
                "response": (
                    ""
                    if tool_calls
                    else (response.text or "")
                ),
            }

        except Exception as error:

            error_message = str(error).upper()

            temporary_error = any(
                code in error_message
                for code in (
                    "503",
                    "429",
                    "UNAVAILABLE",
                    "RESOURCE_EXHAUSTED",
                )
            )

            if temporary_error and attempt < MAX_RETRIES - 1:

                wait_time = 2 ** attempt

                print(
                    f"Gemini temporarily unavailable. "
                    f"Retrying in {wait_time} seconds..."
                )

                time.sleep(wait_time)
                continue

            raise

    raise RuntimeError(
        "Gemini request failed after retries."
    )