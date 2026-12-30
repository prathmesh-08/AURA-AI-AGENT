import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from main import app
from app.tools.registry import execute_tool
from app.services import ai_service
from app.core.auth import (
    AuthenticatedUser,
    get_authenticated_user,
)
from app.agent.nodes import agent_node, tool_execution_node


class TestReliability(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_chat_validation_error_is_safe(self):
        app.dependency_overrides[get_authenticated_user] = lambda: AuthenticatedUser(
            id="test-user",
            email="test@example.com",
            role="authenticated",
            claims={},
        )
        try:
            response = self.client.post(
                "/chat",
                json={"conversation_id": "", "message": ""},
            )
        finally:
            app.dependency_overrides.clear()

        self.assertEqual(response.status_code, 422)
        body = response.json()
        self.assertEqual(body["error"]["code"], "invalid_request")

    def test_missing_bearer_token_returns_401(self):
        response = self.client.post(
            "/chat",
            json={"conversation_id": "test", "message": "hello"},
        )

        self.assertEqual(response.status_code, 401)
        body = response.json()
        self.assertIn("detail", body)
        self.assertNotIn("traceback", body)

    def test_unknown_tool_returns_safe_error(self):
        result = execute_tool("not_a_real_tool", {})
        self.assertIn("not available", result)

    def test_missing_agent_state_is_reported_without_exposing_details(self):
        result = agent_node({
            "contents": [],
            "execution_trace": [],
            "steps": 0,
        })

        self.assertEqual(result["status"], "failed")
        self.assertIn("agent_error", [
            item["event"] for item in result["execution_trace"]
        ])

    def test_missing_conversation_state_blocks_preview_tools(self):
        result = tool_execution_node({
            "contents": [],
            "tool_calls": [{
                "name": "prepare_email_draft",
                "arguments": {},
            }],
            "tool_results": [],
            "execution_trace": [],
        })

        self.assertEqual(result["status"], "failed")
        self.assertIn("tool_execution_error", [
            item["event"] for item in result["execution_trace"]
        ])

    @patch("app.api.routes.chat.remove_last_user_message")
    @patch("app.api.routes.chat.add_user_message")
    def test_database_insert_failure_does_not_roll_back_existing_messages(
        self,
        add_user_message,
        remove_last_user_message,
    ):
        app.dependency_overrides[get_authenticated_user] = lambda: AuthenticatedUser(
            id="test-user",
            email="test@example.com",
            role="authenticated",
            claims={},
        )
        add_user_message.side_effect = RuntimeError("private database failure")

        try:
            response = self.client.post(
                "/chat",
                json={
                    "conversation_id": "database-test",
                    "message": "hello",
                },
            )
        finally:
            app.dependency_overrides.clear()

        self.assertEqual(response.status_code, 502)
        remove_last_user_message.assert_not_called()

    @patch("app.tools.registry.TOOL_REGISTRY")
    def test_tool_exception_returns_safe_error(self, registry):
        def fail(**kwargs):
            del kwargs
            raise TimeoutError("private internal timeout")

        registry.get.return_value = fail
        result = execute_tool("mock_tool", {})

        self.assertEqual(
            result,
            "Tool execution failed. Please try again.",
        )
        self.assertNotIn("private", result)

    @patch("app.services.ai_service.time.sleep")
    def test_gemini_retry_is_limited_to_temporary_error(self, sleep):
        sleep.side_effect = lambda seconds: None

        temporary = RuntimeError("503 UNAVAILABLE")

        with patch.object(
            ai_service.client.models,
            "generate_content",
            side_effect=[temporary, temporary, temporary],
        ):
            with self.assertRaises(RuntimeError):
                ai_service.generate_gemini_response([
                    ai_service.types.Content(
                        role="user",
                        parts=[ai_service.types.Part.from_text(text="hello")],
                    )
                ])

        self.assertEqual(sleep.call_count, 2)

    def test_gemini_malformed_response_is_rejected(self):
        response = ai_service.types.GenerateContentResponse(
            candidates=[]
        )

        with patch.object(
            ai_service.client.models,
            "generate_content",
            return_value=response,
        ):
            with self.assertRaises(ValueError):
                ai_service.generate_gemini_response([
                    ai_service.types.Content(
                        role="user",
                        parts=[ai_service.types.Part.from_text(text="hello")],
                    )
                ])


if __name__ == "__main__":
    unittest.main(verbosity=2)
