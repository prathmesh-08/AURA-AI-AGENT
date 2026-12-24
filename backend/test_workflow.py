
import unittest
from unittest.mock import patch

from app.agent.graph import route_after_agent
from app.agent.nodes import (
    agent_node,
    tool_execution_node,
    fallback_node,
)

class TestAgentWorkflow(unittest.TestCase):

    def test_route_to_tools(self):
        state = {
            "error": "",
            "tool_calls": [{"name": "calculator", "arguments": {}}],
            "steps": 1,
        }

        self.assertEqual(route_after_agent(state), "tools")

    def test_route_to_end(self):
        state = {
            "error": "",
            "tool_calls": [],
            "steps": 0,
        }

        self.assertEqual(route_after_agent(state), "end")

    def test_route_to_fallback_on_error(self):
        state = {
            "error": "Agent error",
            "tool_calls": [],
            "steps": 0,
        }

        self.assertEqual(route_after_agent(state), "fallback")

    def test_maximum_tool_rounds(self):
        state = {
            "error": "",
            "tool_calls": [{"name": "calculator", "arguments": {}}],
            "steps": 6,
        }

        self.assertEqual(route_after_agent(state), "fallback")

    @patch("app.agent.nodes.execute_tool")
    def test_tool_execution(self, mock_execute):
        mock_execute.return_value = "60000"

        state = {
            "contents": [],
            "tool_calls": [
                {
                    "name": "calculator",
                    "arguments": {"expression": "1250 * 48"},
                }
            ],
            "tool_results": [],
            "error": "",
        }

        result = tool_execution_node(state)

        self.assertEqual(
            result["tool_results"][0]["result"],
            "60000",
        )

        self.assertEqual(result["tool_calls"], [])
        self.assertEqual(result["error"], "")

    @patch("app.agent.nodes.generate_gemini_response")
    def test_agent_error_handling(self, mock_gemini):
        mock_gemini.side_effect = RuntimeError("Test error")

        result = agent_node({
            "contents": [],
            "steps": 0,
        })

        self.assertIn("Agent error", result["error"])

    def test_fallback_response(self):
        result = fallback_node({"steps": 0})

        self.assertIn("couldn't complete", result["response"])

    def test_maximum_limit_fallback(self):
        result = fallback_node({"steps": 6})

        self.assertIn("maximum", result["response"])

if __name__ == "__main__":
    unittest.main(verbosity=2)