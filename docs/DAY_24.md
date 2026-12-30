# Day 24 - PDF Q&A and Document Understanding

## Implementation

AURA accepts authenticated PDF uploads, validates them, extracts text page by
page, stores private document metadata and extracted text in Supabase, and
keeps uploaded bytes in a generated backend directory.

### Upload

- Route: `POST /documents/upload`
- Authentication: Supabase bearer token required.
- Accepts `multipart/form-data` with a `file` field.
- Validates the `.pdf` extension, PDF header, file size, and `pypdf` parsing.
- Rejects empty, corrupted, encrypted, and unreadable PDFs.
- The configurable limit is `AURA_PDF_MAX_BYTES`, defaulting to 10 MB and
  capped by the backend at 50 MB.
- Files and metadata receive random UUID document IDs.
- Metadata includes the authenticated `user_id`; every operation checks it.

### Text extraction

- `pypdf.PdfReader` extracts each page separately.
- Extracted text is marked with `[Page N]` sections.
- Empty pages remain represented with their page number.
- Scanned PDFs with insufficient text are marked `needs_ocr`.
- OCR is not implemented because no suitable OCR dependency existed.

### Document management

The `aura_documents` Supabase table stores:

- `id`
- `user_id`
- `filename`
- `file_size`
- `page_count`
- `processing_status`
- `extracted_text`
- `storage_path`
- `created_at`
- `updated_at`

Create the table manually before live use:

```sql
create table if not exists public.aura_documents (
  id uuid primary key,
  user_id text not null,
  filename text not null,
  file_size bigint not null,
  page_count integer not null,
  processing_status text not null,
  extracted_text text not null default '',
  storage_path text not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists aura_documents_user_id_idx
  on public.aura_documents (user_id);
```

Do not expose the table's `storage_path` or `extracted_text` in list responses.
The backend filters every metadata query by the authenticated Supabase user ID.

### Question answering

- Route: `POST /documents/{document_id}/question`
- The basic context approach sends at most 100,000 extracted characters to
  Gemini with explicit `[Page N]` markers.
- Gemini is instructed to answer only from that text.
- If support is unavailable, Gemini must say that it cannot find the answer.
- Page numbers are parsed only from model JSON and cross-checked against the
  page markers supplied to Gemini.
- No vector database or RAG index is implemented for this day.

### API endpoints

- `POST /documents/upload` - validate and store a PDF.
- `GET /documents` - list documents owned by the authenticated user.
- `GET /documents/{document_id}` - retrieve safe metadata for an owned document.
- `GET /documents/{document_id}/text` - retrieve extracted text for an owned
  document.
- `POST /documents/{document_id}/question` - answer a grounded PDF question.
- `DELETE /documents/{document_id}` - delete an owned document and file.

### Security

- Existing Supabase bearer authentication is required for every route.
- Document IDs are UUIDs and file names are sanitized.
- Upload paths are generated; no caller path or upload name controls storage.
- File size is checked before and after the multipart read.
- PDF extension and actual `%PDF-` content are both required.
- Password-protected and corrupted PDFs are rejected.
- Routes never return local storage paths or provider exception details.
- Logs record error types and operations only.

## Tests

Automated backend coverage is in
`backend/test_pdf_documents.py` and covers validation, extraction, page
markers, ownership, listing, scanned PDFs, encrypted PDFs, Gemini page
references, missing answers, and provider failures.

Actual verification:

- Backend: `python -m unittest discover -v`
  - 46 tests passed
- Frontend: `npm test`
  - 4 test files passed
  - 14 tests passed
- Frontend: `npm run lint`
  - passed
- Frontend: `npm run build`
  - passed
- `git diff --check`
  - passed

## Known limitations

- OCR is unavailable.
- Extracted text is stored as plain text and limited in model context.
- Uploaded files are stored on the local backend filesystem, not Supabase
  Storage.
- The local file location must be persistent in deployments.
- Live Supabase table setup is required for real document operations.
- PDF layout and tables may not extract perfectly.
