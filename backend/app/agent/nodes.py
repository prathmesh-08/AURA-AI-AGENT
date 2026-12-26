
from google.genai import types

from app.agent.state import AgentState
from app.services.ai_service import generate_gemini_response
from app.tools.registry import execute_tool

from app.services.draft_service import create_pending_email_draft
from app.services.calendar_event_service import (
    create_pending_calendar_event,
)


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
    """Execute tools with approval-aware sensitive actions."""

    try:
        function_response_parts = []
        new_results = []

        for tool_call in state.get("tool_calls", []):
            tool_name = tool_call["name"]
            arguments = tool_call["arguments"]

            if tool_name == "prepare_email_draft":
                result = create_pending_email_draft(
                    conversation_key=state["conversation_key"],
                    recipient=arguments.get("recipient", ""),
                    subject=arguments.get("subject", ""),
                    body=arguments.get("body", ""),
                    original_message_id=(
                        arguments.get("original_message_id") or None
                    ),
                )

                result_text = (
                    "Email preview prepared successfully. "
                    "It is pending user approval and has NOT been "
                    "saved to Gmail or sent. "
                    f"Approval draft ID: {result['id']}\n"
                    f"To: {result['recipient']}\n"
                    f"Subject: {result['subject']}\n"
                    f"Body:\n{result['body']}\n"
                    "Tell the user to review the preview and approve "
                    "it through the approval action."
                )

            elif tool_name == "prepare_calendar_event":
                result = create_pending_calendar_event(
                    conversation_key=state["conversation_key"],
                    summary=arguments.get("summary", ""),
                    start_time=arguments.get("start_time", ""),
                    end_time=arguments.get("end_time", ""),
                    description=arguments.get("description", ""),
                    location=arguments.get("location", ""),
                )

                result_text = (
                    "Calendar event preview prepared successfully. "
                    "The event is pending user approval and has NOT "
                    "been created in Google Calendar.\n"
                    f"Approval event ID: {result['id']}\n"
                    f"Title: {result['summary']}\n"
                    f"Start: {result['start_time']}\n"
                    f"End: {result['end_time']}\n"
                    f"Location: {result.get('location') or 'Not specified'}\n"
                    "Ask the user to review the preview and explicitly "
                    "approve it before creating the Calendar event."
                )

            else:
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
