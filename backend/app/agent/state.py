
from typing import TypedDict


class AgentState(TypedDict):
    contents: list
    response: str
    tool_calls: list[dict]
    tool_results: list[dict]
    steps: int
    error: str
    status: str
    execution_trace: list[dict]
    conversation_key: str
