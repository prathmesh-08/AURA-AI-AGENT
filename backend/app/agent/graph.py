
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
    """
    Decide whether to execute tools, use fallback,
    or finish the workflow.
    """

    if state.get("error"):
        return "fallback"

    if state.get("tool_calls"):
        if state.get("steps", 0) > MAX_TOOL_ROUNDS:
            return "fallback"

        return "tools"

    return "end"


# Create the LangGraph workflow
workflow = StateGraph(AgentState)

workflow.add_node("agent", agent_node)
workflow.add_node("execute_tools", tool_execution_node)
workflow.add_node("fallback", fallback_node)

# Starting point
workflow.add_edge(START, "agent")

# Conditional routing
workflow.add_conditional_edges(
    "agent",
    route_after_agent,
    {
        "tools": "execute_tools",
        "fallback": "fallback",
        "end": END,
    },
)

# After tool execution, return to the agent
workflow.add_edge("execute_tools", "agent")

# Fallback ends the workflow
workflow.add_edge("fallback", END)

# Compile the graph
agent_graph = workflow.compile()


def run_agent(history: list[dict]) -> str:
    """
    Convert conversation history into Gemini contents,
    execute the LangGraph workflow, and preserve
    exact tool outputs in the final response.
    """

    if not history:
        raise ValueError(
            "Conversation history cannot be empty."
        )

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

    # Initial agent state
    initial_state = {
        "contents": contents,
        "response": "",
        "tool_calls": [],
        "tool_results": [],
        "steps": 0,
        "error": "",
    }

    # Execute the complete workflow
    result = agent_graph.invoke(initial_state)

    final_response = result.get("response", "")

    # Preserve exact outputs returned by tools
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
