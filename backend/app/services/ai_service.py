
import time
import logging
import json
import re
from datetime import datetime
from zoneinfo import ZoneInfo

from google import genai
from google.genai import types

from app.core.config import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GEMINI_EMBEDDING_MODEL,
    AURA_EMBEDDING_DIMENSIONS,
)

from app.tools.gemini_tools import (
    calculator,
    text_analyzer,
    get_latest_emails,
    search_emails,
    get_email_details,
    get_upcoming_events,
    create_task,
    list_tasks,
    complete_task,
    delete_task,
    prepare_email_draft,
    prepare_calendar_event,
)


client = genai.Client(api_key=GEMINI_API_KEY)

MAX_RETRIES = 3
LOCAL_TIMEZONE = ZoneInfo("Asia/Kolkata")
logger = logging.getLogger(__name__)


SYSTEM_INSTRUCTIONS = """
You are AURA, an autonomous personal AI assistant.

AVAILABLE CAPABILITIES:
1. Calculate mathematical expressions.
2. Analyze text.
3. Read and search Gmail.
4. Retrieve upcoming Google Calendar events.
5. Prepare email drafts through an approval-aware workflow.
6. Prepare Calendar event previews through an approval-aware workflow.
7. Create, list, complete and delete personal tasks.

TASK MANAGEMENT RULES:

1. When the user asks to create a task, use create_task.
2. Preserve the user's task title and description.
3. Priority must be low, medium or high. Use medium if unspecified.
4. If a due date is not provided, leave it empty. Never invent one.
5. When the user asks to see tasks, use list_tasks.
6. Use status='pending' for pending tasks when requested.
7. Use status='completed' for completed tasks when requested.
8. Use status='in_progress' when requested.
9. If the user asks to see all tasks, call list_tasks without a status.
10. To complete a task, first identify the correct task using list_tasks.
11. Use the exact task ID returned by the task tool.
12. If multiple tasks could match, ask the user which one.
13. Never invent task IDs or claim a task was changed unless the tool succeeds.
14. Before deleting a task, clearly identify the task and ask the user
    for confirmation. Do not call delete_task until confirmation is given.
15. Report tool failures honestly.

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
4. Never claim the event has been created before explicit approval.
5. Required details are event title, date, start time and end time.
6. If required details are missing or ambiguous, ask a follow-up.
7. Never invent an event duration or end time.
8. Interpret relative dates using the current local timestamp.
9. Use Asia/Kolkata timezone (UTC+05:30) for Indian local times.
10. Pass ISO 8601 timestamps including timezone offset.
11. Preserve the requested title, description and location.
12. Prepare only after all required details are available.
13. Tell the user the preview is pending approval.

EMAIL DRAFTING RULES:

1. Prepare professional email subjects and bodies.
2. Never invent or guess a recipient email address.
3. Ask for the address if it is missing.
4. Ask for missing essential details.
5. For replies, retrieve the original email when its ID is available.
6. Preserve original_message_id for replies.
7. Prepare drafts only when recipient, subject and body are ready.
8. Draft preparation does not send or save the email.
9. Never attempt to send an email.

GENERAL RULES:

1. Use tools when relevant.
2. Never fabricate tool results.
3. If a tool fails, explain the failure.
4. Never expose credentials, access tokens or private secrets.
5. Be clear, helpful and professional.
"""


AURA_TOOLS = [
    calculator,
    text_analyzer,
    get_latest_emails,
    search_emails,
    get_email_details,
    get_upcoming_events,
    create_task,
    list_tasks,
    complete_task,
    delete_task,
    prepare_email_draft,
    prepare_calendar_event,
]


def generate_embedding(text: str, task_type: str) -> list[float]:
    if not text or not text.strip():
        raise ValueError("Embedding text is required.")
    if task_type not in {"RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"}:
        raise ValueError("Unsupported embedding task type.")

    for attempt in range(MAX_RETRIES):
        try:
            response = client.models.embed_content(
                model=GEMINI_EMBEDDING_MODEL,
                contents=text.strip(),
                config=types.EmbedContentConfig(
                    task_type=task_type,
                    output_dimensionality=AURA_EMBEDDING_DIMENSIONS,
                    auto_truncate=True,
                ),
            )
            embeddings = getattr(response, "embeddings", None)
            if not embeddings:
                raise ValueError("Gemini returned no embedding.")

            values = getattr(embeddings[0], "values", None)
            if not isinstance(values, (list, tuple)) or not values:
                raise ValueError("Gemini returned a malformed embedding.")

            embedding = [float(value) for value in values]
            if len(embedding) != AURA_EMBEDDING_DIMENSIONS:
                raise ValueError("Gemini returned an unexpected embedding size.")
            if not all(
                isinstance(value, float)
                and -1e308 < value < 1e308
                for value in embedding
            ):
                raise ValueError("Gemini returned invalid embedding values.")
            return embedding
        except Exception as error:
            error_message = str(error).upper()
            temporary_error = any(
                code in error_message
                for code in (
                    "503",
                    "429",
                    "408",
                    "504",
                    "TIMEOUT",
                    "UNAVAILABLE",
                    "RESOURCE_EXHAUSTED",
                )
            )
            if temporary_error and attempt < MAX_RETRIES - 1:
                wait_time = 2 ** attempt
                logger.warning(
                    "Gemini embedding temporary failure; retry scheduled",
                    extra={
                        "attempt": attempt + 1,
                        "retry_wait_seconds": wait_time,
                        "error_type": type(error).__name__,
                    },
                )
                time.sleep(wait_time)
                continue
            raise

    raise RuntimeError("Gemini embedding request failed after retries.")


def answer_pdf_question(document_context: str, question: str) -> dict:
    """Answer a question only from explicitly extracted PDF context."""

    if not document_context or not document_context.strip():
        raise ValueError("The PDF has no extracted text.")
    if not question or not question.strip():
        raise ValueError("A question is required.")

    prompt = (
        "Answer the user's question only from the PDF text below. "
        "Do not use outside knowledge. If the answer is not supported by "
        "the PDF, say that clearly and use an empty page_numbers list. "
        "Every supporting claim must come from text under an explicit "
        "[Page N] marker. Do not invent page numbers. "
        "Return only valid JSON with exactly these keys: "
        '{"answer":"...", "page_numbers":[1]}.\n\n'
        "PDF TEXT:\n"
        f"{document_context}\n\n"
        "QUESTION:\n"
        f"{question.strip()}"
    )

    for attempt in range(MAX_RETRIES):
        try:
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=[
                    types.Content(
                        role="user",
                        parts=[types.Part.from_text(text=prompt)],
                    )
                ],
            )

            response_text = getattr(response, "text", "") or ""
            cleaned = re.sub(
                r"^```(?:json)?\s*|\s*```$",
                "",
                response_text.strip(),
                flags=re.IGNORECASE,
            )

            try:
                parsed = json.loads(cleaned)
            except json.JSONDecodeError as error:
                raise ValueError(
                    "Gemini returned an invalid PDF answer."
                ) from error

            answer = parsed.get("answer")
            page_numbers = parsed.get("page_numbers")

            if not isinstance(answer, str) or not answer.strip():
                raise ValueError("Gemini returned an empty PDF answer.")
            if not isinstance(page_numbers, list):
                raise ValueError("Gemini returned invalid page references.")

            available_pages = {
                int(match)
                for match in re.findall(
                    r"\[Page\s+(\d+)\]",
                    document_context,
                )
            }
            valid_pages = []
            for page_number in page_numbers:
                if (
                    isinstance(page_number, int)
                    and not isinstance(page_number, bool)
                    and page_number in available_pages
                    and page_number not in valid_pages
                ):
                    valid_pages.append(page_number)

            valid_pages.sort()
            return {
                "answer": answer.strip(),
                "page_numbers": valid_pages,
            }

        except Exception as error:
            error_message = str(error).upper()
            temporary_error = any(
                code in error_message
                for code in (
                    "503",
                    "429",
                    "408",
                    "504",
                    "TIMEOUT",
                    "UNAVAILABLE",
                    "RESOURCE_EXHAUSTED",
                )
            )
            if temporary_error and attempt < MAX_RETRIES - 1:
                wait_time = 2 ** attempt
                logger.warning(
                    "Gemini PDF temporary failure; retry scheduled",
                    extra={
                        "attempt": attempt + 1,
                        "retry_wait_seconds": wait_time,
                        "error_type": type(error).__name__,
                    },
                )
                time.sleep(wait_time)
                continue
            raise

    raise RuntimeError("Gemini PDF request failed after retries.")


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

            if not getattr(model_content, "parts", None):
                raise ValueError(
                    "Gemini returned malformed content."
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

            try:
                text_response = "" if tool_calls else (response.text or "")
            except Exception as error:
                raise ValueError(
                    "Gemini returned an unreadable response."
                ) from error

            return {
                "model_content": model_content,
                "tool_calls": tool_calls,
                "response": text_response,
            }

        except Exception as error:
            error_message = str(error).upper()

            temporary_error = any(
                code in error_message
                for code in (
                    "503",
                    "429",
                    "408",
                    "504",
                    "TIMEOUT",
                    "UNAVAILABLE",
                    "RESOURCE_EXHAUSTED",
                )
            )

            if temporary_error and attempt < MAX_RETRIES - 1:
                wait_time = 2 ** attempt

                logger.warning(
                    "Gemini temporary failure; retry scheduled",
                    extra={
                        "attempt": attempt + 1,
                        "retry_wait_seconds": wait_time,
                        "error_type": type(error).__name__,
                    },
                )

                time.sleep(wait_time)
                continue

            raise

    raise RuntimeError(
        "Gemini request failed after retries."
    )
