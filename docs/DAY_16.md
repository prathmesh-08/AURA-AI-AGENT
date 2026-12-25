# Day 16 - Approval-Based Gmail Email Drafting

## Objective
Implement an approval-based email drafting workflow in AURA AI Agent.

## Features Implemented

1. Natural-language email draft generation using Gemini.
2. Recipient, subject, and body generation.
3. Context-aware replies using existing Gmail messages.
4. Pending email drafts stored in Supabase.
5. Email draft preview before approval.
6. Explicit user approval before saving drafts to Gmail.
7. Email draft rejection workflow.
8. Gmail reply drafts preserve original email context.
9. Draft status tracking in Supabase.

## Technologies Used

- Python
- FastAPI
- Google Gemini API
- Gmail API
- Supabase PostgreSQL
- LangGraph
- Pydantic

## Approval Workflow

1. User requests an email draft.
2. AURA generates the email content.
3. The pending draft is stored in Supabase.
4. User reviews the draft.
5. User approves or rejects it.
6. On approval, AURA saves the draft in Gmail.
7. Supabase tracks the final draft status.

## Security

- Email drafts are not sent automatically.
- Gmail draft creation requires explicit approval.
- Gemini cannot directly create or send Gmail drafts.
- Approval is handled through backend API endpoints.

## Testing

- 15 workflow and state-management unit tests passed.
- Gmail email draft creation verified.
- Context-aware Gmail reply draft creation verified.
- Supabase draft status tracking verified.

## Important Note

Day 16 supports saving approved emails to Gmail Drafts.
Actual email sending is not included in this day's implementation.