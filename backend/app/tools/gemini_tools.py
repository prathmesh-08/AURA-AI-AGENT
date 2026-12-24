
from app.tools.registry import execute_tool

def calculator(expression: str) -> str:
    """Calculate mathematical expressions."""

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