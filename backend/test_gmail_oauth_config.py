import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from app.services import gmail_service


class TestGmailOAuthConfiguration(unittest.TestCase):
    def test_configured_relative_path_resolves_from_backend(self):
        with patch.dict(
            os.environ,
            {"GOOGLE_OAUTH_CLIENT_SECRETS_FILE": "private/client.json"},
        ):
            path = gmail_service._configured_file_path(
                "GOOGLE_OAUTH_CLIENT_SECRETS_FILE",
                gmail_service.CREDENTIALS_FILE,
            )

        self.assertEqual(
            path,
            gmail_service.BASE_DIR / "private" / "client.json",
        )

    def test_new_client_and_token_paths_keep_desktop_flow(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            credentials_file = Path(temporary_directory) / "client.json"
            token_file = Path(temporary_directory) / "gmail-token.json"
            credentials_file.touch()

            credentials = Mock(valid=True)
            credentials.to_json.return_value = "unit-test-token"
            flow = Mock()
            flow.run_local_server.return_value = credentials

            with (
                patch.dict(
                    os.environ,
                    {
                        "GOOGLE_OAUTH_CLIENT_SECRETS_FILE": str(
                            credentials_file
                        ),
                        "GOOGLE_GMAIL_TOKEN_FILE": str(token_file),
                    },
                ),
                patch.object(
                    gmail_service.InstalledAppFlow,
                    "from_client_secrets_file",
                    return_value=flow,
                ) as create_flow,
                patch.object(gmail_service, "build") as build_service,
            ):
                service = gmail_service.get_gmail_service()

            create_flow.assert_called_once_with(
                str(credentials_file),
                gmail_service.SCOPES,
            )
            flow.run_local_server.assert_called_once_with(
                port=0,
                access_type="offline",
                prompt="consent",
            )
            build_service.assert_called_once_with(
                "gmail",
                "v1",
                credentials=credentials,
            )
            self.assertIs(service, build_service.return_value)
            self.assertEqual(
                token_file.read_text(encoding="utf-8"),
                "unit-test-token",
            )

    def test_expired_configured_token_is_refreshed_and_persisted(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            token_file = Path(temporary_directory) / "gmail-token.json"
            token_file.touch()
            credentials = Mock(
                expired=True,
                refresh_token="unit-test-refresh-token",
                valid=True,
            )
            credentials.to_json.return_value = "refreshed-unit-test-token"

            with (
                patch.dict(
                    os.environ,
                    {"GOOGLE_GMAIL_TOKEN_FILE": str(token_file)},
                ),
                patch.object(
                    gmail_service.Credentials,
                    "from_authorized_user_file",
                    return_value=credentials,
                ) as load_credentials,
                patch.object(gmail_service, "build") as build_service,
            ):
                service = gmail_service.get_gmail_service()

            load_credentials.assert_called_once_with(
                str(token_file),
                gmail_service.SCOPES,
            )
            credentials.refresh.assert_called_once()
            self.assertEqual(
                token_file.read_text(encoding="utf-8"),
                "refreshed-unit-test-token",
            )
            self.assertIs(service, build_service.return_value)


if __name__ == "__main__":
    unittest.main(verbosity=2)
