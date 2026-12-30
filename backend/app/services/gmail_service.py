
import base64
import os
from email.message import EmailMessage
from pathlib import Path

from dotenv import load_dotenv
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")

SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]

CREDENTIALS_FILE = BASE_DIR / "credentials.json"
TOKEN_FILE = BASE_DIR / "token.json"


def _configured_file_path(variable_name, default_path):
    configured_path = os.getenv(variable_name, "").strip()

    if not configured_path:
        return default_path

    path = Path(configured_path).expanduser()

    if not path.is_absolute():
        path = BASE_DIR / path

    return path


def get_gmail_service():
    """Authenticate with Google and return Gmail API service."""

    credentials_file = _configured_file_path(
        "GOOGLE_OAUTH_CLIENT_SECRETS_FILE",
        CREDENTIALS_FILE,
    )
    token_file = _configured_file_path(
        "GOOGLE_GMAIL_TOKEN_FILE",
        TOKEN_FILE,
    )

    credentials = None

    if token_file.exists():
        credentials = Credentials.from_authorized_user_file(
            str(token_file),
            SCOPES
        )

    if credentials and credentials.expired and credentials.refresh_token:
        credentials.refresh(Request())

        token_file.write_text(
            credentials.to_json(),
            encoding="utf-8"
        )

    if not credentials or not credentials.valid:
        if not credentials_file.exists():
            raise FileNotFoundError(
                f"OAuth credentials not found: {credentials_file}"
            )

        flow = InstalledAppFlow.from_client_secrets_file(
            str(credentials_file),
            SCOPES
        )

        credentials = flow.run_local_server(
            port=0,
            access_type="offline",
            prompt="consent"
        )

        token_file.write_text(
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
        "reply_to": header_map.get("reply-to", ""),
        "message_id_header": header_map.get("message-id", ""),
        "references": header_map.get("references", ""),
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


def encode_email_message(message):
    """Encode an email message for the Gmail API."""

    return base64.urlsafe_b64encode(
        message.as_bytes()
    ).decode("utf-8")


def create_gmail_draft(to, subject, body):
    """Create a new Gmail draft. This function never sends an email."""

    if not to or not to.strip():
        raise ValueError("Recipient email address is required.")

    if not subject or not subject.strip():
        raise ValueError("Email subject is required.")

    if not body or not body.strip():
        raise ValueError("Email body cannot be empty.")

    message = EmailMessage()
    message["To"] = to.strip()
    message["Subject"] = subject.strip()
    message.set_content(body.strip())

    raw_message = encode_email_message(message)

    service = get_gmail_service()

    result = service.users().drafts().create(
        userId="me",
        body={
            "message": {
                "raw": raw_message
            }
        }
    ).execute()

    return {
        "success": True,
        "draft_id": result.get("id"),
        "message_id": result.get("message", {}).get("id"),
        "recipient": to.strip(),
        "subject": subject.strip(),
        "status": "saved_as_draft",
        "message": "Email saved to Gmail Drafts. It has not been sent."
    }


def create_reply_draft(original_message_id, body):
    """Create a reply draft inside the original Gmail conversation."""

    if not original_message_id:
        raise ValueError("Original email message ID is required.")

    if not body or not body.strip():
        raise ValueError("Reply body cannot be empty.")

    original = get_email_details(original_message_id)

    recipient = original.get("reply_to") or original.get("sender")

    if not recipient:
        raise ValueError("Could not identify the original email sender.")

    original_message_id_header = original.get("message_id_header")

    if not original_message_id_header:
        raise ValueError(
            "Original email is missing its Message-ID header."
        )

    original_subject = original.get("subject", "(No Subject)")

    if original_subject.lower().startswith("re:"):
        reply_subject = original_subject
    else:
        reply_subject = f"Re: {original_subject}"

    references = original.get("references", "").strip()

    if references:
        references = f"{references} {original_message_id_header}"
    else:
        references = original_message_id_header

    message = EmailMessage()
    message["To"] = recipient
    message["Subject"] = reply_subject
    message["In-Reply-To"] = original_message_id_header
    message["References"] = references
    message.set_content(body.strip())

    raw_message = encode_email_message(message)

    service = get_gmail_service()

    result = service.users().drafts().create(
        userId="me",
        body={
            "message": {
                "raw": raw_message,
                "threadId": original.get("thread_id")
            }
        }
    ).execute()

    return {
        "success": True,
        "draft_id": result.get("id"),
        "message_id": result.get("message", {}).get("id"),
        "recipient": recipient,
        "subject": reply_subject,
        "thread_id": original.get("thread_id"),
        "status": "saved_as_draft",
        "message": (
            "Reply saved to the original Gmail conversation. "
            "It has not been sent."
        )
    }
