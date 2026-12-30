
import logging

from app.tools.calculator import calculator
from app.tools.text_analyzer import text_analyzer

from app.services.gmail_service import (
    get_latest_emails,
    search_emails,
    get_email_details,
)

from app.services.calendar_service import get_upcoming_events

from app.services.task_service import (
    create_task as create_task_service,
    list_tasks as list_tasks_service,
    complete_task as complete_task_service,
    delete_task as delete_task_service,
)


TOOL_REGISTRY = {
    "calculator": calculator,
    "text_analyzer": text_analyzer,
    "get_latest_emails": get_latest_emails,
    "search_emails": search_emails,
    "get_email_details": get_email_details,
    "get_upcoming_events": get_upcoming_events,
    "create_task": create_task_service,
    "list_tasks": list_tasks_service,
    "complete_task": complete_task_service,
    "delete_task": delete_task_service,
}

logger = logging.getLogger(__name__)


def execute_tool(tool_name: str, arguments: dict):
    """Find and safely execute a registered tool."""

    tool = TOOL_REGISTRY.get(tool_name)

    if tool is None:
        return f"Error: Tool '{tool_name}' is not available."

    try:
        return tool(**arguments)

    except Exception as error:
        logger.warning(
            "Tool execution failed",
            extra={
                "tool_name": tool_name,
                "error_type": type(error).__name__,
            },
        )
        return "Tool execution failed. Please try again."
