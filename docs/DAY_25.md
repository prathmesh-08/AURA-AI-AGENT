# Day 25 - Advanced RAG and Semantic Document Search

## Architecture overview

Day 24 PDF extraction remains the source of truth for document metadata and
page text. Day 25 adds semantic document chunks, Gemini embeddings, a
pgvector table in Supabase, ownership-scoped vector retrieval, and grounded
answer generation.

## RAG pipeline

1. Upload validates the PDF and extracts text page by page.
2. Text is split into configurable overlapping chunks.
3. Each chunk retains its original page number and document/user IDs.
4. Gemini embeddings are generated for each chunk.
5. The question is embedded with the `RETRIEVAL_QUERY` task type.
6. Supabase pgvector RPC retrieves only chunks for the current document and user.
7. Gemini receives only threshold-qualified retrieved chunk text.
8. The answer and page references are returned with source metadata.

## Chunking

Chunking is performed per PDF page. Word boundaries are preferred. The default
chunk size is 1,200 characters with 150 characters of overlap. Configure:

- `AURA_DOCUMENT_CHUNK_SIZE`
- `AURA_DOCUMENT_CHUNK_OVERLAP`

Empty pages do not create chunks. Very short documents produce one chunk per
page of content.

## Embeddings

The Google GenAI SDK's `client.models.embed_content(...)` API is used:

- `AURA_GEMINI_EMBEDDING_MODEL` (default `gemini-embedding-001`)
- `AURA_EMBEDDING_DIMENSIONS` (default `768`)
- Query embeddings use `RETRIEVAL_QUERY`
- Document embeddings use `RETRIEVAL_DOCUMENT`

Temporary provider errors are retried. Embedding dimensions and malformed
responses are validated before storage. Document chunk indexing is skipped
when chunks already exist.

## Supabase pgvector setup

In Supabase SQL Editor, enable pgvector and run:

`backend/migrations/day25_document_rag.sql`

The migration creates `aura_document_chunks`, a cosine HNSW index, RLS policy,
and `match_document_chunks(...)`. The live database must have this migration
applied. If a different embedding dimension is selected, update both the
SQL `vector(...)` types and the RPC signature consistently.

The table stores:

- `document_id`
- `user_id`
- `chunk_index`
- `page_number`
- `chunk_text`
- `embedding`
- `index_batch_id` (used to scope cleanup to the failed indexing attempt)

## Retrieval configuration

- `AURA_RAG_TOP_K` default `5`, range `1-20`
- `AURA_RAG_SIMILARITY_THRESHOLD` default `0.35`, range `0-1`

The question endpoint accepts optional `top_k` and `similarity_threshold`
overrides.

## Environment variables

- `GEMINI_API_KEY`
- `AURA_GEMINI_EMBEDDING_MODEL`
- `AURA_EMBEDDING_DIMENSIONS`
- `AURA_DOCUMENT_CHUNK_SIZE`
- `AURA_DOCUMENT_CHUNK_OVERLAP`
- `AURA_RAG_TOP_K`
- `AURA_RAG_SIMILARITY_THRESHOLD`
- Existing Supabase and JWT variables from the Day 21-24 setup

## API changes

- `POST /documents/{document_id}/question` now performs semantic retrieval.
- Question responses add `sources`, `retrieved_count`, and
  `sufficient_context`.
- Upload responses report `indexing`, `completed`, or `index_failed`.

## Security

- All document routes still require a validated Supabase bearer token.
- Document and chunk queries require the authenticated `user_id`.
- The vector RPC receives and independently filters by document and user.
- Index inserts rely on the unique document/chunk constraint; failed attempts
  clean up only rows tagged with their own indexing batch ID.
- RLS restricts direct authenticated chunk reads to the same user.
- API responses and logs exclude PDF text and embedding values.
- Gemini receives retrieved chunks only, never the entire document.

## Testing

Run:

```text
cd backend
python -m unittest discover -v
```

Run frontend checks from `frontend`:

```text
npm test
npm run lint
npm run build
```

Tests use mocks for Gemini and Supabase. Live provider and database behavior
is not claimed until the real environment is configured.

Actual automated verification:

- Backend: 55 tests passed, 0 failed
- Frontend test: 4 files passed, 14 tests passed
- Frontend lint: passed
- Frontend build: passed
- `git diff --check`: passed

## Manual verification

1. Configure Gemini and Supabase credentials in local environment files.
2. Apply `backend/migrations/day25_document_rag.sql`.
3. Upload a text PDF through the Documents page.
4. Confirm the document reaches `Indexed and ready`.
5. Ask questions supported and unsupported by the PDF.
6. Confirm supported answers show accurate page references.
7. Confirm unsupported questions return a no-sufficient-context answer.
8. Verify another user's token cannot retrieve chunks or documents.

## Known limitations

- Scanned PDFs still require OCR.
- Live Supabase pgvector migration is required before retrieval works.
- Indexed legacy Day 24 documents need re-upload or re-indexing.
- Gemini and Supabase provider quotas/rate limits remain external constraints.
- PDF layout, tables and extraction quality can affect chunk quality.
