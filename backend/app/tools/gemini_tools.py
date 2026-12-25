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


def get_latest_emails(max_results: int = 5) -> str:
    """
    Fetch the latest emails from the user's Gmail inbox.

    Use this when the user asks to see recent or latest emails.
    max_results controls how many emails to retrieve.
    """

    return execute_tool(
        "get_latest_emails",
        {"max_results": max_results}
    )


def search_emails(query: str, max_results: int = 10) -> str:
    """
    Search the user's Gmail inbox using Gmail search syntax.

    Examples:
    - subject:interview
    - from:example@gmail.com
    - newer_than:7d
    - has:attachment
    - in:inbox interview

    Use this when the user asks to find emails by sender,
    subject, keyword, or date.
    """

    return execute_tool(
        "search_emails",
        {
            "query": query,
            "max_results": max_results,
        }
    )


def get_email_details(message_id: str) -> str:
    """
    Retrieve the complete content of a specific Gmail email.

    Use the message_id returned by get_latest_emails or search_emails.
    """

    return execute_tool(
        "get_email_details",
        {"message_id": message_id}
    )