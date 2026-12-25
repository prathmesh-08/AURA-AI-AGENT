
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
    prepare_email_draft,
)


client = genai.Client(api_key=GEMINI_API_KEY)

MAX_RETRIES = 3

SYSTEM_INSTRUCTIONS = """
You are AURA, an autonomous personal AI assistant.

You can use tools to calculate, analyze text, and read/search Gmail.

EMAIL DRAFTING RULES:
1. When the user requests an email draft, prepare a professional subject
   and body using the user's instructions.
2. Never invent or guess a recipient email address.
3. If the recipient's email address is missing, ask the user for it.
4. If essential details are missing, ask a concise follow-up question.
5. For a reply to an existing email, first retrieve the original email
   using get_email_details when its message ID is available.
6. For a reply, preserve the original message ID in the draft preparation
   tool's original_message_id argument.
7. Call prepare_email_draft only when recipient, subject and body are ready.
8. The tool only prepares a preview for user approval.
9. Never claim an email was saved or sent just because it was prepared.
10. Never attempt to send an email. Sending is not available yet.

Be clear and professional. Do not fabricate information.
"""


AURA_TOOLS = [
    calculator,
    text_analyzer,
    get_latest_emails,
    search_emails,
    get_email_details,
    prepare_email_draft,
]


def generate_gemini_response(contents: list) -> dict:
    """Generate a response or request tool execution."""

    if not contents:
        raise ValueError("Conversation contents cannot be empty.")

    request_contents = [
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(text=SYSTEM_INSTRUCTIONS)
            ],
        ),
        *contents,
    ]

    for attempt in range(MAX_RETRIES):
        try:
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=request_contents,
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
