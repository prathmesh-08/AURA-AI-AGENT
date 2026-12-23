from typing import TypedDict


class AgentState(TypedDict):
    history: list[dict]
    response: str