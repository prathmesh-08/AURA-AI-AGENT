
import re
import logging

from google.genai import types

from app.agent.state import AgentState
from app.services.ai_service import generate_gemini_response
from app.tools.registry import execute_tool

from app.services.draft_service import create_pending_email_draft
from app.services.gmail_service import get_gmail_profile

from app.services.calendar_event_service import (
    create_pending_calendar_event,
)

EMAIL_PATTERN = re.compile(
    r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
)

PLACEHOLDER_DOMAINS = {
    "example.com",
    "example.org",
    "example.net",
    "invalid.com",
}

logger = logging.getLogger(__name__)

TASK_TOOLS = {
    "create_task",
    "list_tasks",
    "complete_task",
    "delete_task",
}

def get_latest_user_message(contents: list) -> str:
    """Find the latest actual user text message."""

    for content in reversed(contents):
        if getattr(content, "role", None) != "user":
            continue

        for part in getattr(content, "parts", []) or []:
            if getattr(part, "function_response", None):
                continue

            message_text = getattr(part, "text", None)

            if message_text:
                return message_text.strip()

    return ""

def is_self_recipient_request(message: str, recipient: str) -> bool:
    """Detect requests to email the connected user's own account."""

    message = message.lower()
    recipient = (recipient or "").strip().lower()

    self_phrases = (
        "to myself",
        "to yourself",
        "to my email",
        "to my own email",
        "email myself",
        "email me",
        "send it to myself",
        "send it to me",
        "to my gmail",
    )

    recipient_is_self = recipient in {
        "me",
        "myself",
        "self",
        "my email",
        "my gmail",
        "yourself",
    }

    return recipient_is_self or any(
        phrase in message for phrase in self_phrases
    )

def resolve_email_recipient(
    recipient: str,
    user_message: str,
) -> str:
    """Resolve self requests from the authenticated Gmail profile."""

    recipient = (recipient or "").strip()

    if is_self_recipient_request(user_message, recipient):
        profile = get_gmail_profile()

        actual_email = (
            profile.get("email_address") or ""
        ).strip()

        if not actual_email:
            raise ValueError(
                "Could not identify the connected Gmail account. "
                "Please provide the recipient email address."
            )

        if not EMAIL_PATTERN.fullmatch(actual_email):
            raise ValueError(
                "The connected Gmail account returned an invalid address."
            )

        return actual_email

    if not recipient or not EMAIL_PATTERN.fullmatch(recipient):
        raise ValueError(
            "Recipient email address is missing or invalid. "
            "Please provide a valid email address."
        )

    domain = recipient.rsplit("@", 1)[1].lower()

    if domain in PLACEHOLDER_DOMAINS:
        raise ValueError(
            "A placeholder email address was detected. "
            "Please provide the actual recipient email address."
        )

    return recipient

def build_verified_email_response(tool_results: list) -> str | None:
    """Build final response using the verified backend recipient."""

    for item in reversed(tool_results):
        if item.get("tool") != "prepare_email_draft":
            continue

        result_text = item.get("result", "")

        if "Email preview prepared successfully." not in result_text:
            continue

        match = re.search(
            r"(?m)^To:\s*(\S+)",
            result_text,
        )

        if not match:
            continue

        verified_recipient = match.group(1).strip()

        if not EMAIL_PATTERN.fullmatch(verified_recipient):
            continue

        arguments = item.get("arguments", {})
        subject = arguments.get("subject", "")
        body = arguments.get("body", "")

        return (
            "I have prepared your email draft successfully.\n\n"
            f"Recipient: {verified_recipient}\n"
            f"Subject: {subject}\n"
            f"Body: {body}\n\n"
            "This draft is pending your approval. "
            "It has NOT been saved to Gmail or sent. "
            "Please review the preview before approving it."
        )

    return None

def agent_node(state: AgentState) -> dict:
    """Generate a response or select tools using Gemini."""

    try:
        contents = state.get("contents", [])
        result = generate_gemini_response(contents)

        updated_contents = list(state["contents"])
        updated_contents.append(result["model_content"])

        tool_calls = result["tool_calls"]

        current_steps = state.get("steps", 0)
        new_steps = current_steps + (1 if tool_calls else 0)

        response = result["response"]

        latest_user_message = get_latest_user_message(
            state.get("contents", [])
        )

        if is_self_recipient_request(latest_user_message, ""):
            verified_response = build_verified_email_response(
                state.get("tool_results", [])
            )

            if verified_response:
                response = verified_response

        status = "running" if tool_calls else "completed"

        trace = state.get("execution_trace", []) + [{
            "event": "agent_decision",
            "step": new_steps,
            "selected_tools": [
                call["name"] for call in tool_calls
            ],
            "status": status,
        }]

        return {
            "contents": updated_contents,
            "response": response,
            "tool_calls": tool_calls,
            "steps": new_steps,
            "error": "",
            "status": status,
            "execution_trace": trace,
        }

    except Exception as error:
        logger.error(
            "AURA agent node failed",
            extra={"error_type": type(error).__name__},
        )

        trace = state.get("execution_trace", []) + [{
            "event": "agent_error",
            "error": type(error).__name__,
        }]

        return {
            "error": f"Agent error: {type(error).__name__}",
            "tool_calls": [],
            "status": "failed",
            "execution_trace": trace,
        }

def tool_execution_node(state: AgentState) -> dict:
    """Execute tools with approval-aware sensitive actions."""

    try:
        conversation_key = state.get("conversation_key")

        function_response_parts = []
        new_results = []

        user_message = get_latest_user_message(
            state.get("contents", [])
        )

        for tool_call in state.get("tool_calls", []):
            tool_name = tool_call["name"]
            arguments = dict(tool_call["arguments"])

            if tool_name == "prepare_email_draft":
                if (
                    not isinstance(conversation_key, str)
                    or not conversation_key.strip()
                ):
                    raise ValueError("Conversation state is missing.")

                try:
                    recipient = resolve_email_recipient(
                        arguments.get("recipient", ""),
                        user_message,
                    )

                except Exception as error:
                    result_text = (
                        "Email draft was NOT created. "
                        f"Recipient verification failed: {error} "
                        "Ask the user to provide or confirm a valid "
                        "recipient email address. Do not invent one."
                    )

                else:
                    try:
                        result = create_pending_email_draft(
                            conversation_key=conversation_key,
                            recipient=recipient,
                            subject=arguments.get("subject", ""),
                            body=arguments.get("body", ""),
                            original_message_id=(
                                arguments.get("original_message_id") or None
                            ),
                        )

                        result_text = (
                            "Email preview prepared successfully. "
                            "It is pending user approval and has NOT been "
                            "saved to Gmail or sent.\n"
                            f"Approval draft ID: {result['id']}\n"
                            f"To: {result['recipient']}\n"
                            f"Subject: {result['subject']}\n"
                            f"Body:\n{result['body']}\n"
                            "Tell the user to review the preview and approve "
                            "it through the approval action."
                        )
                    except Exception as error:
                        logger.warning(
                            "Email draft preview could not be prepared",
                            extra={"error_type": type(error).__name__},
                        )
                        result_text = (
                            "Email draft was NOT created or sent. "
                            "The draft preview service is temporarily "
                            "unavailable. Please try again."
                        )

            elif tool_name == "prepare_calendar_event":
                if (
                    not isinstance(conversation_key, str)
                    or not conversation_key.strip()
                ):
                    raise ValueError("Conversation state is missing.")

                try:
                    result = create_pending_calendar_event(
                        conversation_key=conversation_key,
                        summary=arguments.get("summary", ""),
                        start_time=arguments.get("start_time", ""),
                        end_time=arguments.get("end_time", ""),
                        description=arguments.get("description", ""),
                        location=arguments.get("location", ""),
                    )

                    result_text = (
                        "Calendar event preview prepared successfully. "
                        "The event is pending user approval and has NOT "
                        "been created in Google Calendar.\n"
                        f"Approval event ID: {result['id']}\n"
                        f"Title: {result['summary']}\n"
                        f"Start: {result['start_time']}\n"
                        f"End: {result['end_time']}\n"
                        f"Location: {result.get('location') or 'Not specified'}\n"
                        "Ask the user to review the preview and explicitly "
                        "approve it before creating the Calendar event."
                    )
                except Exception as error:
                    logger.warning(
                        "Calendar event preview could not be prepared",
                        extra={"error_type": type(error).__name__},
                    )
                    result_text = (
                        "Calendar event was NOT created. "
                        "The preview service is temporarily unavailable. "
                        "Please try again."
                    )

            else:
                if tool_name in TASK_TOOLS:
                    if (
                        not isinstance(conversation_key, str)
                        or not conversation_key.strip()
                    ):
                        raise ValueError("Conversation state is missing.")
                    arguments["conversation_key"] = conversation_key

                try:
                    result = execute_tool(tool_name, arguments)
                    result_text = str(result)
                except Exception as error:
                    logger.warning(
                        "One agent tool failed",
                        extra={
                            "tool_name": tool_name,
                            "error_type": type(error).__name__,
                        },
                    )
                    result_text = (
                        f"The '{tool_name}' tool failed. "
                        "No successful tool result is available."
                    )

            new_results.append({
                "tool": tool_name,
                "arguments": arguments,
                "result": result_text,
            })

            function_response_parts.append(
                types.Part.from_function_response(
                    name=tool_name,
                    response={"result": result_text},
                )
            )

        updated_contents = list(state["contents"])

        updated_contents.append(
            types.Content(
                role="user",
                parts=function_response_parts,
            )
        )

        trace = state.get("execution_trace", []) + [{
            "event": "tool_execution",
            "tools": [
                item["tool"] for item in new_results
            ],
            "status": "success",
        }]

        return {
            "contents": updated_contents,
            "tool_calls": [],
            "tool_results": (
                state.get("tool_results", []) + new_results
            ),
            "error": "",
            "status": "running",
            "execution_trace": trace,
        }

    except Exception as error:
        logger.error(
            "AURA tool execution node failed",
            extra={"error_type": type(error).__name__},
        )

        trace = state.get("execution_trace", []) + [{
            "event": "tool_execution_error",
            "error": type(error).__name__,
        }]

        return {
            "error": f"Tool execution error: {type(error).__name__}",
            "tool_calls": [],
            "status": "failed",
            "execution_trace": trace,
        }

def fallback_node(state: AgentState) -> dict:
    """Handle workflow failures and execution limits."""

    if state.get("steps", 0) > 5:
        message = (
            "AURA stopped the task because the maximum "
            "tool execution limit was reached."
        )
        status = "limit_reached"

    else:
        message = (
            "Sorry, AURA couldn't complete that request "
            "because an internal error occurred. Please try again."
        )
        status = "failed"

    trace = state.get("execution_trace", []) + [{
        "event": "fallback",
        "status": status,
    }]

    return {
        "response": message,
        "tool_calls": [],
        "status": status,
        "execution_trace": trace,
    }