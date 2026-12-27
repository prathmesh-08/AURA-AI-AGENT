# Day 21 - Google Cloud Project Setup Foundation

## Objective

Prepare the Google Cloud and Gmail OAuth setup required for Day 22 without
enabling APIs, creating OAuth credentials, or changing AURA's Gmail
implementation.

## Current AURA Gmail architecture

AURA uses Google's installed-application OAuth flow in the FastAPI backend:

- Gmail scopes are declared in `backend/app/services/gmail_service.py`.
- OAuth client configuration is read from `backend/credentials.json`.
- Gmail refresh/access credentials are stored in `backend/token.json`.
- Calendar uses the same OAuth client file and a separate
  `backend/calendar_token.json`.
- The current Gmail scope is
  `https://www.googleapis.com/auth/gmail.modify`. This supports the existing
  read/search and draft operations; it does not mean AURA sends email.
- Gmail draft creation is protected by AURA's approval workflow.

These are backend-only files. Do not put Google OAuth credentials or tokens in
the frontend, a browser bundle, source code, screenshots, logs, or documentation.

## Day 21 scope

This day prepares the project and documents prerequisites. It does **not**:

- Enable Gmail or Calendar APIs in Google Cloud.
- Configure or publish the OAuth consent screen.
- Create, download, or install an OAuth client JSON file.
- Run OAuth, connect a Gmail account, or call Gmail/Calendar APIs.
- Change Gmail scopes, token handling, or AURA application code.

Those console/API/OAuth actions belong to Day 22.

## Beginner Google Cloud project preparation

1. Sign in to [Google Cloud Console](https://console.cloud.google.com/) using
   the Google account that will own the project.
2. Create a dedicated project for AURA. Use a clear project name, for example
   `AURA Personal Assistant`; Google assigns a unique project ID.
3. Save the project name and project ID in a private password manager or other
   private project notes. Do not add account identifiers or credentials to
   this repository.
4. Decide who will test AURA:
   - A personal Gmail account can use an **External** consent-screen audience.
   - A Google Workspace organization may use **Internal** only if its
     administrator permits the app and all intended users belong to that
     organization.
5. Confirm that the intended Gmail account is available and that the account
   owner can approve access. For Workspace accounts, ask the administrator
   whether third-party OAuth access and Gmail scopes are allowed.
6. Stop here for Day 21. Do not enable APIs or create OAuth credentials yet.
   Day 22 will perform and verify those console steps.

Google's Cloud Console labels and requirements may change. Follow the current
official Google documentation during Day 22 rather than relying on screenshots
or copied credentials.

## Gmail integration prerequisites for Day 22

- A dedicated Google Cloud project and its project ID.
- A Gmail account authorized by its owner for development/testing.
- A decision about External vs. Workspace Internal audience.
- For External testing, the tester's Google account must be added as a test
  user while the OAuth app remains in Testing.
- Workspace administrator approval where organization policy requires it.
- Gmail API enablement in the selected project.
- OAuth consent-screen/app configuration and the minimum scope required by
  the current implementation.
- An OAuth client type compatible with `InstalledAppFlow` and AURA's local
  loopback redirect flow. Do not select a web-client flow without changing and
  reviewing the implementation in a separately approved task.
- A plan for secure local storage of the downloaded OAuth client JSON and the
  generated token file.

The current `gmail.modify` scope is broader than read-only Gmail access and
requires careful consent and security handling. Any scope reduction is an
implementation change and must be checked against the existing read and draft
features before applying it.

For OAuth consent apps left in External/Testing, Google may expire refresh
tokens after seven days when Gmail scopes are requested. Treat this as a
development limitation; production verification/publishing requirements must
be reviewed before deployment.

## Local environment configuration

Backend application secrets belong in `backend/.env`, created locally from
`backend/.env.example`. The current Gmail implementation does not load Google
OAuth client ID or secret values from environment variables; it reads the
downloaded client JSON from `backend/credentials.json`. Do not add unused
`GOOGLE_CLIENT_ID` or `GOOGLE_CLIENT_SECRET` variables as though the current
code consumes them.

Frontend settings belong in `frontend/.env.local`, created locally from
`frontend/.env.local.example`. Only public Supabase URL and publishable/anon
key values belong there. Never place a Google OAuth client secret, refresh
token, access token, Supabase service-role key, or JWT signing secret in a
`NEXT_PUBLIC_*` variable.

## Secret and token handling checklist

- Keep `backend/.env`, `frontend/.env.local`, `backend/credentials.json`,
  `backend/token.json`, and `backend/calendar_token.json` local and untracked.
- These exact local paths are ignored and untracked in the current repository.
  Ignore rules do not remove files that were already tracked, so continue to
  confirm repository status before committing.
- Restrict local file permissions and do not share credentials through chat,
  email, screenshots, issue reports, or logs.
- Do not log the content of environment variables, credential JSON, or token
  files.
- If a credential or token has ever been committed or shared, revoke/rotate it
  in Google Cloud and remove sensitive content from Git history before
  distributing the repository.
- Use separate Google Cloud projects and test accounts for development and
  production.

## Day 22 handoff

Day 22 can begin after the project owner has recorded the private Google Cloud
project ID, chosen the OAuth audience, and confirmed the intended test account
and any Workspace administrator restrictions. Day 22 should then enable the
required APIs and configure OAuth deliberately, without changing AURA's
approval-based Gmail behavior.

## Verification

- Gmail code paths and OAuth file locations were inspected; no live Google API
  calls were made as part of Day 21.
- Local environment and OAuth files were not opened for contents or modified.
- No Google API was enabled and no OAuth credentials were generated.
