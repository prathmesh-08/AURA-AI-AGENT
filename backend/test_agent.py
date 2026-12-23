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

response = run_agent(history)

print("\nAURA AGENT RESPONSE:")
print(response)