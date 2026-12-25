
from app.tools.registry import execute_tool


def calculator(expression: str) -> str:
    """Calculate mathematical expressions safely."""

    return execute_tool("calculator", {"expression": expression})


def text_analyzer(text: str) -> str:
    """Analyze text for word count, character count and reading time."""

    return execute_tool("text_analyzer", {"text": text})


def get_latest_emails(max_results: int = 5) -> str:
    """Fetch recent emails from the user's Gmail inbox."""

    return execute_tool(
        "get_latest_emails",
        {"max_results": max_results}
    )


def search_emails(query: str, max_results: int = 10) -> str:
    """Search Gmail by sender, subject, keyword or date."""

    return execute_tool(
        "search_emails",
        {
            "query": query,
            "max_results": max_results,
        }
    )


def get_email_details(message_id: str) -> str:
    """Retrieve the complete content of a specific Gmail email."""

    return execute_tool(
        "get_email_details",
        {"message_id": message_id}
    )


def prepare_email_draft(
    recipient: str,
    subject: str,
    body: str,
    original_message_id: str = "",
) -> str:
    """
    Prepare an email preview for the user.

    This function is handled by AURA's approval-aware workflow.
    It must never create or send a Gmail message directly.
    """

    return "Email draft preparation must be handled by AURA's approval workflow."
