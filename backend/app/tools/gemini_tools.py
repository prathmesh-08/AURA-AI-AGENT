
from app.tools.registry import execute_tool


def calculator_tool(expression: str) -> str:
    """
    Calculate mathematical expressions.

    Use this tool for arithmetic calculations,
    multiplication, division, addition and subtraction.
    """

    return execute_tool(
        "calculator",
        {"expression": expression}
    )
