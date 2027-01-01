create extension if not exists vector;

create table if not exists public.aura_document_chunks (
  id uuid primary key default gen_random_uuid(),
  document_id uuid not null references public.aura_documents(id) on delete cascade,
  user_id text not null,
  chunk_index integer not null,
  page_number integer not null,
  chunk_text text not null,
  embedding vector(768) not null,
  index_batch_id uuid not null default gen_random_uuid(),
  created_at timestamptz not null default now(),
  unique (document_id, chunk_index)
);

alter table public.aura_document_chunks
  add column if not exists index_batch_id uuid;

update public.aura_document_chunks
set index_batch_id = gen_random_uuid()
where index_batch_id is null;

alter table public.aura_document_chunks
  alter column index_batch_id set default gen_random_uuid(),
  alter column index_batch_id set not null;

create index if not exists aura_document_chunks_document_id_idx
  on public.aura_document_chunks (document_id);

create index if not exists aura_document_chunks_user_id_idx
  on public.aura_document_chunks (user_id);

create index if not exists aura_document_chunks_embedding_idx
  on public.aura_document_chunks
  using hnsw (embedding vector_cosine_ops);

alter table public.aura_document_chunks enable row level security;

drop policy if exists "Users read their own document chunks"
  on public.aura_document_chunks;

create policy "Users read their own document chunks"
  on public.aura_document_chunks
  for select
  to authenticated
  using (user_id = auth.uid()::text);

create or replace function public.match_document_chunks(
  query_embedding vector(768),
  query_user_id text,
  query_document_id uuid,
  match_count integer default 5,
  match_threshold double precision default 0.35
)
returns table (
  id uuid,
  document_id uuid,
  user_id text,
  chunk_index integer,
  page_number integer,
  chunk_text text,
  similarity double precision
)
language sql
stable
security invoker
as $$
  select
    chunks.id,
    chunks.document_id,
    chunks.user_id,
    chunks.chunk_index,
    chunks.page_number,
    chunks.chunk_text,
    1 - (chunks.embedding <=> query_embedding) as similarity
  from public.aura_document_chunks as chunks
  where chunks.document_id = query_document_id
    and chunks.user_id = query_user_id
    and 1 - (chunks.embedding <=> query_embedding) >= match_threshold
  order by chunks.embedding <=> query_embedding
  limit greatest(match_count, 1);
$$;

grant execute on function public.match_document_chunks(
  vector(768),
  text,
  uuid,
  integer,
  double precision
) to authenticated, service_role;
