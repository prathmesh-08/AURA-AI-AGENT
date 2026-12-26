
from app.tools.registry import execute_tool


def calculator(expression: str) -> str:
    """Calculate mathematical expressions safely."""

    return execute_tool(
        "calculator",
        {"expression": expression}
    )


def text_analyzer(text: str) -> str:
    """Analyze text for word count, character count and reading time."""

    return execute_tool(
        "text_analyzer",
        {"text": text}
    )


def get_latest_emails(max_results: int = 5):
    """Fetch recent emails from the user's Gmail inbox."""

    return execute_tool(
        "get_latest_emails",
        {"max_results": max_results}
    )


def search_emails(query: str, max_results: int = 10):
    """Search Gmail by sender, subject, keyword or date."""

    return execute_tool(
        "search_emails",
        {
            "query": query,
            "max_results": max_results
        }
    )


def get_email_details(message_id: str):
    """Retrieve the complete content of a specific Gmail email."""

    return execute_tool(
        "get_email_details",
        {"message_id": message_id}
    )


def get_upcoming_events(max_results: int = 10):
    """Fetch upcoming events from the user's Google Calendar."""

    return execute_tool(
        "get_upcoming_events",
        {"max_results": max_results}
    )


def prepare_email_draft(
    recipient: str,
    subject: str,
    body: str,
    original_message_id: str = "",
) -> str:
    """Prepare an email preview for user approval."""

    return (
        "Email draft preparation must be handled "
        "by AURA's approval workflow."
    )


def prepare_calendar_event(
    summary: str,
    start_time: str,
    end_time: str,
    description: str = "",
    location: str = "",
) -> str:
    """Prepare a Google Calendar event preview for approval."""

    return (
        "Calendar event preparation must be handled "
        "by AURA's approval workflow."
    )
