from app.services.ai_service import generate_ai_response
from app.agent.state import AgentState


def generate_response_node(state: AgentState) -> dict:
    """Generate AI response using conversation history."""

    history = state["history"]

    answer = generate_ai_response(history)

    return {
        "response": answer
    }