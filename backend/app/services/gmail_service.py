
import base64
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]

BASE_DIR = Path(__file__).resolve().parents[2]
CREDENTIALS_FILE = BASE_DIR / "credentials.json"
TOKEN_FILE = BASE_DIR / "token.json"


def get_gmail_service():
    """Authenticate with Google and return Gmail API service."""

    credentials = None

    if TOKEN_FILE.exists():
        credentials = Credentials.from_authorized_user_file(
            str(TOKEN_FILE),
            SCOPES
        )

    if credentials and credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())

        TOKEN_FILE.write_text(
            credentials.to_json(),
            encoding="utf-8"
        )

    if not credentials or not credentials.valid:
        if not CREDENTIALS_FILE.exists():
            raise FileNotFoundError(
                f"OAuth credentials not found: {CREDENTIALS_FILE}"
            )

        flow = InstalledAppFlow.from_client_secrets_file(
            str(CREDENTIALS_FILE),
            SCOPES
        )

        credentials = flow.run_local_server(
            port=0,
            access_type="offline",
            prompt="consent"
        )

        TOKEN_FILE.write_text(
            credentials.to_json(),
            encoding="utf-8"
        )

    return build("gmail", "v1", credentials=credentials)


def get_gmail_profile():
    """Return connected Gmail account information."""

    service = get_gmail_service()

    profile = service.users().getProfile(userId="me").execute()

    return {
        "email_address": profile.get("emailAddress"),
        "messages_total": profile.get("messagesTotal"),
        "threads_total": profile.get("threadsTotal")
    }


def decode_email_body(payload):
    """Extract readable text from Gmail MIME payload."""

    plain_text = []
    html_text = []

    def extract_parts(part):
        mime_type = part.get("mimeType", "")
        body_data = part.get("body", {}).get("data")

        if body_data:
            decoded = base64.urlsafe_b64decode(
                body_data + "=" * (-len(body_data) % 4)
            ).decode("utf-8", errors="replace")

            if mime_type == "text/plain":
                plain_text.append(decoded)
            elif mime_type == "text/html":
                html_text.append(decoded)

        for child in part.get("parts", []):
            extract_parts(child)

    extract_parts(payload)

    if plain_text:
        return "\n".join(plain_text)

    if html_text:
        return "\n".join(html_text)

    return ""


def extract_email_details(message):
    """Convert Gmail API message data into a readable dictionary."""

    payload = message.get("payload", {})
    headers = payload.get("headers", [])

    header_map = {
        header.get("name", "").lower(): header.get("value", "")
        for header in headers
    }

    return {
        "id": message.get("id"),
        "thread_id": message.get("threadId"),
        "sender": header_map.get("from", ""),
        "to": header_map.get("to", ""),
        "subject": header_map.get("subject", "(No Subject)"),
        "date": header_map.get("date", ""),
        "snippet": message.get("snippet", ""),
        "body": decode_email_body(payload)
    }


def get_latest_emails(max_results=10):
    """Fetch the latest emails from the inbox."""

    if not 1 <= max_results <= 50:
        raise ValueError("max_results must be between 1 and 50.")

    service = get_gmail_service()

    result = service.users().messages().list(
        userId="me",
        labelIds=["INBOX"],
        maxResults=max_results
    ).execute()

    messages = result.get("messages", [])
    emails = []

    for message in messages:
        details = service.users().messages().get(
            userId="me",
            id=message["id"],
            format="full"
        ).execute()

        emails.append(extract_email_details(details))

    return emails


def search_emails(query, max_results=10):
    """Search Gmail using Gmail search syntax."""

    if not query or not query.strip():
        raise ValueError("Search query cannot be empty.")

    if not 1 <= max_results <= 50:
        raise ValueError("max_results must be between 1 and 50.")

    service = get_gmail_service()

    result = service.users().messages().list(
        userId="me",
        q=query.strip(),
        maxResults=max_results
    ).execute()

    messages = result.get("messages", [])
    emails = []

    for message in messages:
        details = service.users().messages().get(
            userId="me",
            id=message["id"],
            format="full"
        ).execute()

        emails.append(extract_email_details(details))

    return emails


def get_email_details(message_id):
    """Fetch the complete details of one email."""

    if not message_id:
        raise ValueError("Email message ID is required.")

    service = get_gmail_service()

    message = service.users().messages().get(
        userId="me",
        id=message_id,
        format="full"
    ).execute()

    return extract_email_details(message)
