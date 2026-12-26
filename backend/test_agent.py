
from app.agent.graph import run_agent

history = [
    {
        "role": "user",
        "parts": [
            {
                "text": "Hello AURA! Explain what an AI agent is in two lines."
            }
        ]
    }
]

conversation_key = "test_agent_conversation"

response = run_agent(history, conversation_key)

print("\nAURA AGENT RESPONSE:")
print(response)
