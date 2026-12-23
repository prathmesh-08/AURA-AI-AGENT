from langgraph.graph import StateGraph, START, END

from app.agent.state import AgentState
from app.agent.nodes import generate_response_node


# Create workflow
workflow = StateGraph(AgentState)

# Add node
workflow.add_node(
    "generate_response",
    generate_response_node
)

# Connect nodes
workflow.add_edge(START, "generate_response")
workflow.add_edge("generate_response", END)

# Compile workflow
agent_graph = workflow.compile()


def run_agent(history: list[dict]) -> str:

    result = agent_graph.invoke({
        "history": history,
        "response": ""
    })

    return result["response"]
