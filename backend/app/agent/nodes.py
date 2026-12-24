
from google.genai import types

from app.agent.state import AgentState
from app.services.ai_service import generate_gemini_response
from app.tools.registry import execute_tool

def agent_node(state: AgentState) -> dict:
    """Generate a response or select tools using Gemini."""

    try:
        result = generate_gemini_response(state["contents"])

        updated_contents = list(state["contents"])
        updated_contents.append(result["model_content"])

        tool_calls = result["tool_calls"]
        current_steps = state.get("steps", 0)

        new_steps = current_steps + (1 if tool_calls else 0)

        status = "running" if tool_calls else "completed"

        trace = state.get("execution_trace", []) + [{
            "event": "agent_decision",
            "step": new_steps,
            "selected_tools": [
                call["name"] for call in tool_calls
            ],
            "status": status,
        }]

        return {
            "contents": updated_contents,
            "response": result["response"],
            "tool_calls": tool_calls,
            "steps": new_steps,
            "error": "",
            "status": status,
            "execution_trace": trace,
        }

    except Exception as error:
        print(
            f"AURA AGENT NODE ERROR: "
            f"{type(error).__name__}: {error}"
        )

        trace = state.get("execution_trace", []) + [{
            "event": "agent_error",
            "error": type(error).__name__,
        }]

        return {
            "error": f"Agent error: {type(error).__name__}",
            "tool_calls": [],
            "status": "failed",
            "execution_trace": trace,
        }

def tool_execution_node(state: AgentState) -> dict:
    """Execute selected tools and preserve their exact outputs."""

    try:
        function_response_parts = []
        new_results = []

        for tool_call in state.get("tool_calls", []):

            tool_name = tool_call["name"]
            arguments = tool_call["arguments"]

            result = execute_tool(tool_name, arguments)
            result_text = str(result)

            new_results.append({
                "tool": tool_name,
                "arguments": arguments,
                "result": result_text,
            })

            function_response_parts.append(
                types.Part.from_function_response(
                    name=tool_name,
                    response={"result": result_text},
                )
            )

        updated_contents = list(state["contents"])

        updated_contents.append(
            types.Content(
                role="user",
                parts=function_response_parts,
            )
        )

        trace = state.get("execution_trace", []) + [{
            "event": "tool_execution",
            "tools": [item["tool"] for item in new_results],
            "status": "success",
        }]

        return {
            "contents": updated_contents,
            "tool_calls": [],
            "tool_results": (
                state.get("tool_results", []) + new_results
            ),
            "error": "",
            "status": "running",
            "execution_trace": trace,
        }

    except Exception as error:
        print(
            f"AURA TOOL EXECUTION ERROR: "
            f"{type(error).__name__}: {error}"
        )

        trace = state.get("execution_trace", []) + [{
            "event": "tool_execution_error",
            "error": type(error).__name__,
        }]

        return {
            "error": f"Tool execution error: {type(error).__name__}",
            "tool_calls": [],
            "status": "failed",
            "execution_trace": trace,
        }

def fallback_node(state: AgentState) -> dict:
    """Handle workflow failures and execution limits."""

    if state.get("steps", 0) > 5:
        message = (
            "AURA stopped the task because the maximum "
            "tool execution limit was reached."
        )
        status = "limit_reached"

    else:
        message = (
            "Sorry, AURA couldn't complete that request "
            "because an internal error occurred. Please try again."
        )
        status = "failed"

    trace = state.get("execution_trace", []) + [{
        "event": "fallback",
        "status": status,
    }]

    return {
        "response": message,
        "tool_calls": [],
        "status": status,
        "execution_trace": trace,
    }