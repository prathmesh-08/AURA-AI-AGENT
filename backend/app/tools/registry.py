
from app.tools.calculator import calculator
from app.tools.text_analyzer import text_analyzer

from app.services.gmail_service import (
    get_latest_emails,
    search_emails,
    get_email_details,
)


# Only read-only Gmail tools and safe utility tools
# are available to Gemini through this registry.
# Gmail draft creation is deliberately excluded.
TOOL_REGISTRY = {
    "calculator": calculator,
    "text_analyzer": text_analyzer,
    "get_latest_emails": get_latest_emails,
    "search_emails": search_emails,
    "get_email_details": get_email_details,
}


def execute_tool(tool_name: str, arguments: dict):
    """Find and safely execute a registered tool."""

    tool = TOOL_REGISTRY.get(tool_name)

    if tool is None:
        return f"Error: Tool '{tool_name}' is not available."

    try:
        return tool(**arguments)

    except Exception as error:
        print(
            f"TOOL ERROR [{tool_name}]: "
            f"{type(error).__name__}: {error}"
        )
        return f"Tool execution failed: {type(error).__name__}"
