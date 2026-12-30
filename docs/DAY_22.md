# Day 22 - Gmail OAuth and Google Cloud integration

## Status and scope

This document records the repository-side integration and the Google Cloud
Console steps still required from the project owner. Console settings and a
live Gmail authorization cannot be verified from this repository.

The target project supplied for this setup is:

- Project name: `AURA-AI-AGENT`
- Project ID: `aura-ai-agent-518708`

## Existing AURA Gmail behavior

Day 22 reuses the existing Gmail implementation; it does not add another
service or route.

- `backend/app/services/gmail_service.py` uses Google's installed-app OAuth
  flow and the single scope
  `https://www.googleapis.com/auth/gmail.modify`.
- The existing service refreshes expired credentials when a refresh token is
  present, then persists the refreshed token.
- Gmail profile, inbox reading, search, message details, and draft creation
  already exist.
- AURA's authenticated approval route saves a draft only after explicit
  approval. It does not send the message.
- By default, the OAuth client file and Gmail token file remain
  `backend/credentials.json` and `backend/token.json`. The Calendar integration
  continues to use its own `backend/calendar_token.json`.

The Gmail scope is classified as **restricted** by Google's Gmail API scope
documentation. It is intentionally unchanged in this work. It allows more
than AURA's current read-and-draft operations; reducing it is a separate
authorization change that must be validated against all existing operations.

## Google Cloud Console setup

Use the Google account that owns or can edit the target project.

1. Open [Google Cloud Console](https://console.cloud.google.com/) and use the
   project selector to choose project ID `aura-ai-agent-518708`. Check the
   project ID, not only the display name.
2. Open **APIs & Services > Library**, find **Gmail API**, and enable it for
   this project. If it already says enabled, leave it enabled. No Gmail API
   key is needed; AURA authenticates with OAuth.
3. Open **Google Auth Platform > Branding**. If prompted to configure it, enter
   an app name, a support email, and a developer contact email, review the
   user-data policy, and save. Use contact details you control.
4. Choose the audience in **Google Auth Platform > Audience**:
   - **Personal** is an option for a one-person setup when the app creator is
     the only Google account that will authorize it. Google says this choice
     is one-time and cannot later be changed to External or Internal.
   - **External** is for personal Gmail accounts and users outside one
     Workspace organization. For a development setup, leave publishing status
     as **Testing**, then add the exact Google account(s) to **Test users**.
     Google currently limits Testing to 100 listed test users. Since AURA
     requests a Gmail scope beyond basic profile/email scopes, a test user's
     authorization and refresh token expire seven days after consent; repeat
     consent when needed.
   - **Internal** is only for members of the Google Workspace organization
     that owns the Cloud project. It is not suitable for arbitrary personal
     Gmail accounts. Workspace administrators may also need to allow this
     restricted Gmail scope.
5. In **Google Auth Platform > Data Access**, add the exact current scope:
   `https://www.googleapis.com/auth/gmail.modify`
   Do not add Gmail send, Calendar, or other scopes for this Day 22 Gmail
   setup. If you later publish an External app for general use, review Google's
   OAuth verification and restricted-scope requirements first.
6. Open **Google Auth Platform > Clients**, click **Create client**, select
   **Desktop app**, give it a recognizable name, and create it. If the current
   UI offers the optional **Use this client for an AI-powered agent** setting,
   select it for AURA's AI-assisted draft workflow.
7. Download the OAuth client JSON. Do not paste it into chat, screenshots,
   source files, or logs. Store it as a private local file outside Git, for
   example:
   `C:\Users\<your-windows-user>\.config\aura\gmail-oauth-client.json`

### OAuth callback and redirect URI

AURA calls `InstalledAppFlow.run_local_server(port=0, ...)`. On the machine
running the Python process, the library starts a temporary local loopback
listener on an available port, opens the system browser for Google consent,
and handles the callback locally. This is not a FastAPI or frontend callback
route.

Create a **Desktop app** OAuth client, not a Web application client. Do not
copy the frontend URL or invent a fixed web redirect URI. The loopback port is
selected at runtime, so there is no fixed redirect URI to enter for this
implementation. The Python process and browser must be able to use the same
machine's local loopback listener; a remote/container-hosted backend requires
a different OAuth design and is outside this change.

## Local file configuration

The existing credential and token files are not changed by this repository
update. To use the newly downloaded client without replacing those files, add
these optional settings to your private `backend/.env`:

```dotenv
GOOGLE_OAUTH_CLIENT_SECRETS_FILE=C:\Users\<your-windows-user>\.config\aura\gmail-oauth-client.json
GOOGLE_GMAIL_TOKEN_FILE=C:\Users\<your-windows-user>\.config\aura\gmail-token.json
```

Use your actual Windows user folder and make sure the target directory exists.
Absolute paths are supported. Relative paths resolve from the `backend`
directory. Prefer absolute paths outside the repository. If you choose a
relative path under the repository, make sure it is ignored by Git before
creating the file. If the settings are blank or absent, the old default file
paths continue to work. Keep the client JSON and generated token private and
untracked; do not put either in the frontend.

The separate token path is useful when switching Cloud projects: an existing
refresh token was issued to the previous OAuth client and should not be
silently reused with a new client. Leaving `GOOGLE_GMAIL_TOKEN_FILE` unset
preserves the prior token behavior and default path.

## Safe local verification

After completing the Console steps and setting the local paths, from the
`backend` directory run:

```powershell
python -c "from app.services.gmail_service import get_gmail_profile; profile = get_gmail_profile(); assert profile.get('email_address'); print('Gmail profile check passed')"
```

On the first run, Google's consent page should open; complete consent using a
Personal account or an External test user as configured above. This command
checks the profile without printing the account address, message contents, or
credential/token data. It exercises authorization, the local callback, token
creation, and a Gmail API profile request.

To check existing inbox, search, and message-detail reads without printing
email contents, run:

```powershell
python -c "from app.services.gmail_service import get_latest_emails, get_email_details, search_emails; emails = get_latest_emails(1); results = search_emails('in:inbox', 1); details_ok = bool(emails) and bool(get_email_details(emails[0]['id'])); print('Gmail read/search/details checks passed' if details_ok and isinstance(results, list) else 'Gmail read/search/details checks completed; inbox may be empty')"
```

The existing `backend/test_gmail_connection.py` prints email metadata and body
content, so do not use it when console output must avoid exposing mailbox data.

Draft behavior still requires the existing authenticated approval workflow.
To exercise it live, prepare a test draft, review it, and approve it through
AURA; that operation creates a Gmail draft and does not send it. Do not approve
an unintended draft. The local automated tests cover configuration without
calling Google or creating real drafts.

## Repository-side change and limits

The service now accepts optional `GOOGLE_OAUTH_CLIENT_SECRETS_FILE` and
`GOOGLE_GMAIL_TOKEN_FILE` paths from the backend environment, including
`backend/.env`; existing defaults, Gmail scopes, local callback behavior,
refresh logic, Gmail features, and approval flow remain unchanged.

No live Google Cloud Console settings or Gmail connection were verified during
the repository change. Google may update Console labels and verification
requirements; consult the official pages:

- [Enable the Gmail API](https://console.cloud.google.com/apis/enableflow;apiid=gmail.googleapis.com)
- [Configure the OAuth consent screen](https://developers.google.com/workspace/guides/configure-oauth-consent)
- [Google OAuth Desktop app flow](https://developers.google.com/identity/protocols/oauth2/native-app)
- [Manage app audience and Testing status](https://support.google.com/cloud/answer/15549945)
- [Gmail API scope classifications](https://developers.google.com/workspace/gmail/api/auth/scopes)
