
from google.genai import types

from app.agent.state import AgentState
from app.services.ai_service import generate_gemini_response
from app.tools.registry import execute_tool


def agent_node(state: AgentState) -> dict:
    """
    Ask Gemini to generate an answer or select tools.
    """

    try:
        result = generate_gemini_response(state["contents"])

        updated_contents = list(state["contents"])
        updated_contents.append(result["model_content"])

        tool_calls = result["tool_calls"]

        return {
            "contents": updated_contents,
            "response": result["response"],
            "tool_calls": tool_calls,
            "steps": state.get("steps", 0) + (
                1 if tool_calls else 0
            ),
            "error": "",
        }

    except Exception as error:
        print(
            f"AURA AGENT NODE ERROR: "
            f"{type(error).__name__}: {error}"
        )

        return {
            "error": f"Agent error: {type(error).__name__}",
            "tool_calls": [],
        }


def tool_execution_node(state: AgentState) -> dict:
    """
    Execute Gemini-selected tools through the central registry.
    Preserve exact tool outputs for verification.
    """

    try:
        function_response_parts = []
        new_results = []

        for tool_call in state.get("tool_calls", []):

            tool_name = tool_call["name"]
            arguments = tool_call["arguments"]

            result = execute_tool(tool_name, arguments)
            result_text = str(result)

            # Preserve the exact original tool output
            new_results.append({
                "tool": tool_name,
                "arguments": arguments,
                "result": result_text,
            })

            # Send the tool result back to Gemini
            function_response_parts.append(
                types.Part.from_function_response(
                    name=tool_name,
                    response={
                        "result": result_text
                    },
                )
            )

        updated_contents = list(state["contents"])

        updated_contents.append(
            types.Content(
                role="user",
                parts=function_response_parts,
            )
        )

        return {
            "contents": updated_contents,
            "tool_calls": [],
            "tool_results": (
                state.get("tool_results", []) + new_results
            ),
            "error": "",
        }

    except Exception as error:
        print(
            f"AURA TOOL EXECUTION ERROR: "
            f"{type(error).__name__}: {error}"
        )

        return {
            "error": f"Tool execution error: {type(error).__name__}",
            "tool_calls": [],
        }


def fallback_node(state: AgentState) -> dict:
    """
    Provide a safe fallback when an error occurs
    or the maximum tool execution limit is exceeded.
    """

    if state.get("steps", 0) > 5:
        message = (
            "AURA stopped the task because the maximum "
            "tool execution limit was reached."
        )
    else:
        message = (
            "Sorry, AURA couldn't complete that request "
            "because an internal error occurred. "
            "Please try again."
        )

    return {
        "response": message,
        "tool_calls": [],
    }
