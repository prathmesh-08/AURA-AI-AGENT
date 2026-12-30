# AURA AI Agent

AURA is a personal AI assistant with a FastAPI backend and a Next.js frontend.
The backend currently includes Gemini, Supabase, Gmail, and Google Calendar
integrations.

## Google Cloud and Gmail setup

See [Day 22: Gmail OAuth and Google Cloud integration](./docs/DAY_22.md) for
the current-project setup, OAuth configuration, local credential paths, and
verification steps. [Day 21](./docs/DAY_21.md) records the original
prerequisites and design constraints.

## Local environment files

- Copy `backend/.env.example` to `backend/.env` and fill in values locally.
- Copy `frontend/.env.local.example` to `frontend/.env.local` and fill in
  public Supabase configuration locally.
- Never commit local environment files, Google OAuth credentials, or OAuth
  token files.