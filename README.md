# AURA AI Agent

AURA is a personal AI assistant with a FastAPI backend and a Next.js frontend.
The backend currently includes Gemini, Supabase, Gmail, and Google Calendar
integrations.

## Google Cloud and Gmail setup

See [Day 21: Google Cloud setup](./docs/DAY_21.md) for the Google Cloud project
preparation checklist, Gmail OAuth prerequisites, local secret handling, and
the handoff to Day 22.

## Local environment files

- Copy `backend/.env.example` to `backend/.env` and fill in values locally.
- Copy `frontend/.env.local.example` to `frontend/.env.local` and fill in
  public Supabase configuration locally.
- Never commit local environment files, Google OAuth credentials, or OAuth
  token files.