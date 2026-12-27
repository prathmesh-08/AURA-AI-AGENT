import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import jwt
from fastapi import HTTPException
from fastapi.testclient import TestClient

import app.core.auth as auth
from main import app


TEST_SECRET = "test-only-supabase-jwt-secret-32chars"
TEST_ISSUER = "https://test-project.supabase.co/auth/v1"


def create_token(
    *,
    subject: str = "00000000-0000-4000-8000-000000000001",
    expires_at: datetime | None = None,
):
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": subject,
            "email": "test@example.com",
            "role": "authenticated",
            "aud": "authenticated",
            "iss": TEST_ISSUER,
            "iat": int(now.timestamp()),
            "exp": int(
                (expires_at or now + timedelta(minutes=5)).timestamp()
            ),
        },
        TEST_SECRET,
        algorithm="HS256",
    )


class TestSupabaseJWTAuthentication(unittest.TestCase):
    def setUp(self):
        self.secret_patch = patch.object(
            auth,
            "SUPABASE_JWT_SECRET",
            TEST_SECRET,
        )
        self.url_patch = patch.object(
            auth,
            "SUPABASE_URL",
            "https://test-project.supabase.co",
        )
        self.audience_patch = patch.object(
            auth,
            "SUPABASE_JWT_AUDIENCE",
            "authenticated",
        )
        self.secret_patch.start()
        self.url_patch.start()
        self.audience_patch.start()

    def tearDown(self):
        self.audience_patch.stop()
        self.url_patch.stop()
        self.secret_patch.stop()

    def test_missing_bearer_token(self):
        with self.assertRaises(HTTPException) as context:
            auth.get_authenticated_user(None)

        self.assertEqual(context.exception.status_code, 401)

    def test_invalid_token(self):
        with self.assertRaises(HTTPException) as context:
            auth.verify_supabase_access_token("invalid.token.value")

        self.assertEqual(context.exception.status_code, 401)

    def test_expired_token(self):
        token = create_token(
            expires_at=datetime.now(timezone.utc) - timedelta(seconds=1)
        )

        with self.assertRaises(HTTPException) as context:
            auth.verify_supabase_access_token(token)

        self.assertEqual(context.exception.status_code, 401)

    def test_valid_authenticated_session(self):
        claims = auth.verify_supabase_access_token(create_token())

        self.assertEqual(
            claims["sub"],
            "00000000-0000-4000-8000-000000000001",
        )
        self.assertEqual(claims["role"], "authenticated")

    def test_chat_route_returns_401_without_token(self):
        client = TestClient(app)
        response = client.post(
            "/chat",
            json={
                "conversation_id": "security-test",
                "message": "Hello",
            },
        )

        self.assertEqual(response.status_code, 401)


if __name__ == "__main__":
    unittest.main(verbosity=2)
