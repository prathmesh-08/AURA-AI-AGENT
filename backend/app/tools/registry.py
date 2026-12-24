
from app.tools.calculator import calculator
from app.tools.text_analyzer import text_analyzer


# Central registry of available AURA tools
TOOL_REGISTRY = {
    "calculator": calculator,
    "text_analyzer": text_analyzer,
}


def execute_tool(tool_name: str, arguments: dict):
    """
    Find and safely execute a registered tool.
    """

    tool = TOOL_REGISTRY.get(tool_name)

    if tool is None:
        return f"Error: Tool '{tool_name}' is not available."

    try:
        return tool(**arguments)

    except Exception as error:
        return f"Tool execution failed: {type(error).__name__}"
