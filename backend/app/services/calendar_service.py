
from datetime import datetime, timezone
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build


SCOPES = ["https://www.googleapis.com/auth/calendar.events"]

BASE_DIR = Path(__file__).resolve().parents[2]
CREDENTIALS_FILE = BASE_DIR / "credentials.json"
TOKEN_FILE = BASE_DIR / "calendar_token.json"


def get_calendar_service():
    """Authenticate and return Google Calendar API service."""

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

    return build("calendar", "v3", credentials=credentials)


def get_calendar_profile():
    """Verify access to the primary calendar using events scope."""

    service = get_calendar_service()

    result = service.events().list(
        calendarId="primary",
        maxResults=1,
        singleEvents=True
    ).execute()

    return {
        "calendar_id": "primary",
        "access": "connected",
        "calendar_access_verified": True,
        "events_found": len(result.get("items", []))
    }


def get_upcoming_events(max_results=10):
    """Fetch upcoming events from the primary calendar."""

    if not 1 <= max_results <= 50:
        raise ValueError("max_results must be between 1 and 50.")

    service = get_calendar_service()

    now = datetime.now(timezone.utc).isoformat()

    result = service.events().list(
        calendarId="primary",
        timeMin=now,
        maxResults=max_results,
        singleEvents=True,
        orderBy="startTime"
    ).execute()

    events = []

    for event in result.get("items", []):
        events.append({
            "id": event.get("id"),
            "summary": event.get("summary", "(No title)"),
            "description": event.get("description", ""),
            "start": event.get("start", {}),
            "end": event.get("end", {}),
            "location": event.get("location", ""),
            "status": event.get("status", "")
        })

    return events


def create_calendar_event(
    summary,
    start_time,
    end_time,
    description="",
    location=""
):
    """Create an event. Call only after explicit user approval."""

    if not summary or not summary.strip():
        raise ValueError("Event title is required.")

    start = datetime.fromisoformat(start_time)
    end = datetime.fromisoformat(end_time)

    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError("Start and end must include timezone offsets.")

    if end <= start:
        raise ValueError("End time must be after start time.")

    service = get_calendar_service()

    event = {
        "summary": summary.strip(),
        "description": description,
        "location": location,
        "start": {
            "dateTime": start.isoformat()
        },
        "end": {
            "dateTime": end.isoformat()
        }
    }

    result = service.events().insert(
        calendarId="primary",
        body=event
    ).execute()

    return {
        "success": True,
        "event_id": result.get("id"),
        "summary": result.get("summary"),
        "html_link": result.get("htmlLink"),
        "status": result.get("status")
    }
