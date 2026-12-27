
from app.tools.registry import execute_tool


def calculator(expression: str) -> str:
    """Calculate mathematical expressions safely."""
    return execute_tool("calculator", {"expression": expression})


def text_analyzer(text: str) -> str:
    """Analyze text for word count, character count and reading time."""
    return execute_tool("text_analyzer", {"text": text})


def get_latest_emails(max_results: int = 5):
    """Fetch recent emails from Gmail."""
    return execute_tool("get_latest_emails", {"max_results": max_results})


def search_emails(query: str, max_results: int = 10):
    """Search Gmail."""
    return execute_tool(
        "search_emails",
        {"query": query, "max_results": max_results},
    )


def get_email_details(message_id: str):
    """Retrieve a complete Gmail email."""
    return execute_tool("get_email_details", {"message_id": message_id})


def get_upcoming_events(max_results: int = 10):
    """Fetch upcoming Google Calendar events."""
    return execute_tool("get_upcoming_events", {"max_results": max_results})


def create_task(
    title: str,
    description: str = "",
    due_date: str | None = None,
    priority: str = "medium",
):
    """Create a task in AURA's task manager."""
    return execute_tool(
        "create_task",
        {
            "title": title,
            "description": description,
            "due_date": due_date,
            "priority": priority,
        },
    )


def list_tasks(status: str | None = None):
    """List the user's AURA tasks. Optionally filter by status."""
    return execute_tool("list_tasks", {"status": status})


def complete_task(task_id: str):
    """Mark an existing AURA task as completed."""
    return execute_tool("complete_task", {"task_id": task_id})


def delete_task(task_id: str):
    """Delete an existing AURA task."""
    return execute_tool("delete_task", {"task_id": task_id})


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
    """Prepare a Calendar event preview for user approval."""
    return (
        "Calendar event preparation must be handled "
        "by AURA's approval workflow."
    )
