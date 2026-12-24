
import unittest
from unittest.mock import patch

from google.genai import types

from app.agent.nodes import (
    agent_node,
    tool_execution_node,
    fallback_node,
)

class TestAgentStateManagement(unittest.TestCase):

    def setUp(self):
        self.state = {
            "contents": [],
            "response": "",
            "tool_calls": [],
            "tool_results": [],
            "steps": 0,
            "error": "",
            "status": "running",
            "execution_trace": [],
        }

    @patch("app.agent.nodes.generate_gemini_response")
    def test_completed_status(self, mock_gemini):

        mock_gemini.return_value = {
            "model_content": types.Content(
                role="model",
                parts=[types.Part.from_text(text="Hello")],
            ),
            "tool_calls": [],
            "response": "Hello",
        }

        result = agent_node(self.state)

        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["response"], "Hello")

    @patch("app.agent.nodes.generate_gemini_response")
    def test_running_status(self, mock_gemini):

        mock_gemini.return_value = {
            "model_content": types.Content(
                role="model",
                parts=[types.Part.from_text(text="")],
            ),
            "tool_calls": [
                {
                    "name": "calculator",
                    "arguments": {"expression": "10 * 10"},
                }
            ],
            "response": "",
        }

        result = agent_node(self.state)

        self.assertEqual(result["status"], "running")
        self.assertEqual(result["steps"], 1)

    @patch("app.agent.nodes.execute_tool")
    def test_tool_result_tracking(self, mock_execute):

        mock_execute.return_value = "100"

        state = {
            **self.state,
            "tool_calls": [
                {
                    "name": "calculator",
                    "arguments": {"expression": "10 * 10"},
                }
            ],
        }

        result = tool_execution_node(state)

        self.assertEqual(result["status"], "running")
        self.assertEqual(
            result["tool_results"][0]["result"],
            "100",
        )

        self.assertEqual(
            result["execution_trace"][-1]["event"],
            "tool_execution",
        )

    @patch("app.agent.nodes.generate_gemini_response")
    def test_agent_error_status(self, mock_gemini):

        mock_gemini.side_effect = RuntimeError("Test error")

        result = agent_node(self.state)

        self.assertEqual(result["status"], "failed")
        self.assertIn("agent_error", [
            item["event"] for item in result["execution_trace"]
        ])

    def test_fallback_failed_status(self):

        result = fallback_node(self.state)

        self.assertEqual(result["status"], "failed")

    def test_fallback_limit_status(self):

        state = {
            **self.state,
            "steps": 6,
        }

        result = fallback_node(state)

        self.assertEqual(result["status"], "limit_reached")

    def test_execution_trace_is_preserved(self):

        state = {
            **self.state,
            "execution_trace": [
                {"event": "previous_step"}
            ],
        }

        result = fallback_node(state)

        self.assertEqual(
            result["execution_trace"][0]["event"],
            "previous_step",
        )

        self.assertEqual(
            result["execution_trace"][-1]["event"],
            "fallback",
        )

if __name__ == "__main__":
    unittest.main(verbosity=2)