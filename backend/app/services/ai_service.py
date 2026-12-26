
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from google import genai
from google.genai import types

from app.core.config import GEMINI_API_KEY, GEMINI_MODEL

from app.tools.gemini_tools import (
    calculator,
    text_analyzer,
    get_latest_emails,
    search_emails,
    get_email_details,
    get_upcoming_events,
    prepare_email_draft,
    prepare_calendar_event,
)


client = genai.Client(api_key=GEMINI_API_KEY)

MAX_RETRIES = 3
LOCAL_TIMEZONE = ZoneInfo("Asia/Kolkata")


SYSTEM_INSTRUCTIONS = """
You are AURA, an autonomous personal AI assistant.

You can use tools to:
1. Calculate mathematical expressions.
2. Analyze text.
3. Read and search Gmail.
4. Retrieve upcoming Google Calendar events.
5. Prepare email drafts through an approval-aware workflow.
6. Prepare Calendar event previews through an approval-aware workflow.

GOOGLE CALENDAR READ RULES:

1. When the user asks about upcoming meetings, events,
   appointments or their schedule, use get_upcoming_events.
2. Default to 10 events unless the user specifies otherwise.
3. Present event titles and available dates/times clearly.
4. Distinguish all-day events from timed events.
5. Never invent calendar events or event details.
6. Do not claim an event has been created, updated or deleted
   based only on reading calendar data.

GOOGLE CALENDAR EVENT PREPARATION RULES:

1. When the user asks to schedule or create an event,
   prepare an event preview using prepare_calendar_event.
2. Never create or modify a Google Calendar event directly.
3. The preparation tool only saves a pending preview.
4. Never claim the event has been created before the user
   explicitly approves it through the approval API.
5. Required details are event title, date, start time and end time.
6. If any required detail is missing or ambiguous, ask a concise
   follow-up question instead of guessing.
7. If the user gives a start time but no duration or end time,
   ask for the duration or end time. Do not invent one.
8. Interpret relative dates using the current local date and time
   provided with the request.
9. Use Asia/Kolkata timezone (UTC+05:30) for Indian local times.
10. Pass start_time and end_time as ISO 8601 timestamps including
    the timezone offset, for example:
    2027-01-05T11:00:00+05:30
11. Preserve the user's requested event title, description
    and location.
12. Do not call the preparation tool until all required details
    are available.
13. After preparation, show the event preview and tell the user
    that it is pending approval and has not yet been created.

EMAIL DRAFTING RULES:

1. When the user requests an email draft, prepare a professional
   subject and body using the user's instructions.
2. Never invent or guess a recipient email address.
3. If the recipient's email address is missing, ask the user for it.
4. If essential details are missing, ask a concise follow-up question.
5. For a reply to an existing email, first retrieve the original email
   using get_email_details when its message ID is available.
6. For a reply, preserve the original message ID in the draft
   preparation tool's original_message_id argument.
7. Call prepare_email_draft only when recipient, subject and body
   are ready.
8. The tool only prepares a preview for user approval.
9. Never claim an email was saved or sent just because it was prepared.
10. Never attempt to send an email. Sending is not available yet.

GENERAL RULES:

1. Use tools when they are relevant to the user's request.
2. Never fabricate tool results.
3. If a tool fails, clearly explain that the operation failed.
4. Do not expose credentials, access tokens or private secrets.
5. Be clear, helpful and professional.
"""


AURA_TOOLS = [
    calculator,
    text_analyzer,
    get_latest_emails,
    search_emails,
    get_email_details,
    get_upcoming_events,
    prepare_email_draft,
    prepare_calendar_event,
]


def generate_gemini_response(contents: list) -> dict:
    """Generate a response or request tool execution."""

    if not contents:
        raise ValueError("Conversation contents cannot be empty.")

    current_local_time = datetime.now(
        LOCAL_TIMEZONE
    ).isoformat()

    current_time_instruction = (
        "CURRENT LOCAL DATE AND TIME: "
        f"{current_local_time}\n"
        "LOCAL TIMEZONE: Asia/Kolkata (UTC+05:30).\n"
        "Use this timestamp when interpreting relative dates."
    )

    request_contents = [
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(
                    text=SYSTEM_INSTRUCTIONS
                    + "\n\n"
                    + current_time_instruction
                )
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
