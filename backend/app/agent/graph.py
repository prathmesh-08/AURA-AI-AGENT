
from google.genai import types
from langgraph.graph import StateGraph, START, END

from app.agent.state import AgentState
from app.agent.nodes import (
    agent_node,
    tool_execution_node,
    fallback_node,
)

MAX_TOOL_ROUNDS = 5


def route_after_agent(state: AgentState) -> str:
    """Control the next workflow step."""

    if state.get("error"):
        return "fallback"

    if state.get("tool_calls"):
        if state.get("steps", 0) > MAX_TOOL_ROUNDS:
            return "fallback"

        return "tools"

    return "end"


workflow = StateGraph(AgentState)

workflow.add_node("agent", agent_node)
workflow.add_node("execute_tools", tool_execution_node)
workflow.add_node("fallback", fallback_node)

workflow.add_edge(START, "agent")

workflow.add_conditional_edges(
    "agent",
    route_after_agent,
    {
        "tools": "execute_tools",
        "fallback": "fallback",
        "end": END,
    },
)

workflow.add_edge("execute_tools", "agent")
workflow.add_edge("fallback", END)

agent_graph = workflow.compile()


def run_agent(history: list[dict], conversation_key: str) -> str:
    """Run AURA with conversation-aware state management."""

    if not history:
        raise ValueError(
            "Conversation history cannot be empty."
        )

    if not conversation_key or not conversation_key.strip():
        raise ValueError("Conversation ID cannot be empty.")

    contents = []

    for message in history:
        role = message.get("role")
        parts = message.get("parts", [])

        message_text = "\n".join(
            part["text"]
            for part in parts
            if isinstance(part, dict) and "text" in part
        )

        if role in ("user", "model") and message_text.strip():
            contents.append(
                types.Content(
                    role=role,
                    parts=[
                        types.Part.from_text(text=message_text)
                    ],
                )
            )

    if not contents:
        raise ValueError(
            "No valid conversation messages found."
        )

    initial_state = {
        "contents": contents,
        "response": "",
        "tool_calls": [],
        "tool_results": [],
        "steps": 0,
        "error": "",
        "status": "running",
        "execution_trace": [],
        "conversation_key": conversation_key,
    }

    result = agent_graph.invoke(initial_state)

    final_response = result.get("response", "")
    tool_results = result.get("tool_results", [])

    if tool_results:
        verified_output = "\n\nVerified Tool Results:\n"

        for item in tool_results:
            verified_output += (
                f"\nTool: {item['tool']}\n"
                f"{item['result']}\n"
            )

        final_response += verified_output

    return final_response
