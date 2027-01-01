import os
import uuid
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.core.config import (
    PDF_MAX_UPLOAD_BYTES,
    AURA_DOCUMENT_CHUNK_SIZE,
    AURA_DOCUMENT_CHUNK_OVERLAP,
    AURA_RAG_TOP_K,
    AURA_RAG_SIMILARITY_THRESHOLD,
)
from app.services.database_service import get_database
from app.services.ai_service import generate_embedding


DOCUMENT_TABLE = "aura_documents"
DOCUMENT_CHUNK_TABLE = "aura_document_chunks"
BASE_DIR = Path(__file__).resolve().parents[2]
DOCUMENT_UPLOAD_DIR = BASE_DIR / "uploads"
MAX_CONTEXT_CHARS = 100_000

supabase = get_database()


class DocumentValidationError(ValueError):
    pass


class DocumentNotFoundError(LookupError):
    pass


def validate_pdf_upload(filename: str, content: bytes) -> None:
    if not filename or not filename.lower().endswith(".pdf"):
        raise DocumentValidationError("Only PDF files are supported.")
    if not content:
        raise DocumentValidationError("The PDF file is empty.")
    if len(content) > PDF_MAX_UPLOAD_BYTES:
        raise DocumentValidationError("The PDF exceeds the upload size limit.")
    if not content.startswith(b"%PDF-"):
        raise DocumentValidationError("The uploaded file is not a valid PDF.")


def extract_pdf_pages(content: bytes) -> dict:
    if not content:
        raise DocumentValidationError("The PDF file is empty.")

    try:
        reader = PdfReader(BytesIO(content), strict=True)

        if reader.is_encrypted:
            raise DocumentValidationError(
                "The PDF is password-protected and cannot be processed."
            )
        if len(reader.pages) == 0:
            raise DocumentValidationError("The PDF contains no readable pages.")

        pages = []
        total_text_length = 0

        for page_number, page in enumerate(reader.pages, start=1):
            try:
                text = (page.extract_text() or "").strip()
            except Exception as error:
                raise DocumentValidationError(
                    "A PDF page could not be read."
                ) from error

            total_text_length += len(text)
            pages.append({
                "page_number": page_number,
                "text": text,
            })

        is_scanned = total_text_length < 20
        status = "needs_ocr" if is_scanned else "completed"
        message = (
            "No readable text was found. This PDF may contain scanned "
            "images. OCR is not available yet."
            if is_scanned
            else ""
        )
        marked_text = "\n\n".join(
            f"[Page {page['page_number']}]\n{page['text']}"
            for page in pages
        )

        return {
            "page_count": len(pages),
            "pages": pages,
            "extracted_text": marked_text,
            "status": status,
            "message": message,
        }
    except DocumentValidationError:
        raise
    except (PdfReadError, ValueError) as error:
        raise DocumentValidationError(
            "The PDF is corrupted or unreadable."
        ) from error
    except Exception as error:
        raise DocumentValidationError(
            "The PDF could not be processed."
        ) from error


def chunk_document_pages(
    pages: list[dict],
    chunk_size: int = AURA_DOCUMENT_CHUNK_SIZE,
    overlap: int = AURA_DOCUMENT_CHUNK_OVERLAP,
) -> list[dict]:
    if chunk_size < 1:
        raise ValueError("Chunk size must be positive.")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("Chunk overlap must be non-negative and smaller than chunk size.")

    chunks = []
    chunk_index = 0

    for page in pages:
        page_number = int(page["page_number"])
        text = str(page.get("text") or "").strip()
        if not text:
            continue

        start = 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            if end < len(text):
                boundary = text.rfind(" ", start + 1, end)
                if boundary > start:
                    end = boundary

            chunk_text = text[start:end].strip()
            if chunk_text:
                chunks.append({
                    "chunk_index": chunk_index,
                    "page_number": page_number,
                    "chunk_text": chunk_text,
                })
                chunk_index += 1

            if end >= len(text):
                break
            start = max(start + 1, end - overlap)

    return chunks


def _safe_filename(filename: str) -> str:
    name = os.path.basename(filename).strip()
    name = "".join(
        character
        for character in name
        if character.isascii() and (
            character.isalnum()
            or character in (" ", "-", "_", ".")
        )
    )
    return name[:200] or "document.pdf"


def _owned_document(document_id: str, user_id: str) -> dict:
    response = (
        supabase.table(DOCUMENT_TABLE)
        .select("*")
        .eq("id", document_id)
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    if not response.data:
        raise DocumentNotFoundError("Document not found.")
    return response.data[0]


def _update_document_status(
    document_id: str,
    user_id: str,
    status: str,
) -> None:
    payload = {
        "processing_status": status,
    }
    try:
        (
            supabase.table(DOCUMENT_TABLE)
            .update(payload)
            .eq("id", document_id)
            .eq("user_id", user_id)
            .execute()
        )
    except Exception as error:
        raise RuntimeError(
            "Document processing status could not be updated."
        ) from error


def _existing_chunk_count(document_id: str, user_id: str) -> int:
    try:
        response = (
            supabase.table(DOCUMENT_CHUNK_TABLE)
            .select("id")
            .eq("document_id", document_id)
            .eq("user_id", user_id)
            .limit(1)
            .execute()
        )
        return len(response.data or [])
    except Exception as error:
        raise RuntimeError(
            "Existing document chunks could not be checked."
        ) from error


def _delete_index_batch(
    document_id: str,
    user_id: str,
    index_batch_id: str,
) -> None:
    (
        supabase.table(DOCUMENT_CHUNK_TABLE)
        .delete()
        .eq("document_id", document_id)
        .eq("user_id", user_id)
        .eq("index_batch_id", index_batch_id)
        .execute()
    )


def _is_unique_violation(error: Exception) -> bool:
    return getattr(error, "code", None) == "23505"


def index_document_chunks(
    document_id: str,
    user_id: str,
    pages: list[dict],
) -> dict:
    if _existing_chunk_count(document_id, user_id):
        return {"chunk_count": 0, "already_indexed": True}

    chunks = chunk_document_pages(pages)
    if not chunks:
        raise RuntimeError("The document has no text to index.")

    index_batch_id = str(uuid.uuid4())
    payload = []
    for chunk in chunks:
        embedding = generate_embedding(
            chunk["chunk_text"],
            "RETRIEVAL_DOCUMENT",
        )
        payload.append({
            "document_id": document_id,
            "user_id": user_id,
            "chunk_index": chunk["chunk_index"],
            "page_number": chunk["page_number"],
            "chunk_text": chunk["chunk_text"],
            "embedding": embedding,
            "index_batch_id": index_batch_id,
        })

    try:
        response = (
            supabase.table(DOCUMENT_CHUNK_TABLE)
            .insert(payload)
            .execute()
        )
        if not response.data:
            raise RuntimeError("Document chunks could not be saved.")
    except Exception as error:
        try:
            _delete_index_batch(document_id, user_id, index_batch_id)
        except Exception:
            raise RuntimeError(
                "Document chunk indexing failed and partial chunks "
                "could not be cleaned up."
            ) from error

        if _is_unique_violation(error) and _existing_chunk_count(
            document_id,
            user_id,
        ):
            return {"chunk_count": 0, "already_indexed": True}
        raise RuntimeError("Document chunk indexing failed.") from error

    return {
        "chunk_count": len(payload),
        "already_indexed": False,
    }


def retrieve_document_chunks(
    user_id: str,
    document_id: str,
    question: str,
    top_k: int = AURA_RAG_TOP_K,
    similarity_threshold: float = AURA_RAG_SIMILARITY_THRESHOLD,
) -> list[dict]:
    if not question or not question.strip():
        raise ValueError("A question is required.")

    query_embedding = generate_embedding(
        question.strip(),
        "RETRIEVAL_QUERY",
    )
    response = supabase.rpc(
        "match_document_chunks",
        {
            "query_embedding": query_embedding,
            "query_user_id": user_id,
            "query_document_id": document_id,
            "match_count": top_k,
            "match_threshold": similarity_threshold,
        },
    ).execute()

    rows = response.data or []
    owned_rows = []
    for row in rows:
        if (
            str(row.get("document_id")) == str(document_id)
            and str(row.get("user_id")) == str(user_id)
        ):
            owned_rows.append({
                "chunk_id": row.get("id"),
                "chunk_index": row.get("chunk_index"),
                "page_number": int(row["page_number"]),
                "chunk_text": str(row.get("chunk_text") or ""),
                "similarity": float(row.get("similarity") or 0.0),
            })
    return owned_rows


def upload_document(user_id: str, filename: str, content: bytes) -> dict:
    validate_pdf_upload(filename, content)
    extracted = extract_pdf_pages(content)

    document_id = str(uuid.uuid4())
    safe_user_id = "".join(
        character
        for character in user_id
        if character.isascii() and (
            character.isalnum() or character in ("-", "_")
        )
    )
    user_directory = DOCUMENT_UPLOAD_DIR / (safe_user_id or "unknown")
    user_directory.mkdir(parents=True, exist_ok=True)
    storage_path = user_directory / f"{document_id}.pdf"

    try:
        storage_path.write_bytes(content)
    except Exception as error:
        raise RuntimeError("The document could not be stored.") from error

    payload = {
        "id": document_id,
        "user_id": user_id,
        "filename": _safe_filename(filename),
        "file_size": len(content),
        "page_count": extracted["page_count"],
        "processing_status": (
            "indexing"
            if extracted["status"] == "completed"
            else extracted["status"]
        ),
        "extracted_text": extracted["extracted_text"],
        "storage_path": str(storage_path),
    }

    try:
        response = (
            supabase.table(DOCUMENT_TABLE)
            .insert(payload)
            .execute()
        )
        if not response.data:
            raise RuntimeError("Document metadata could not be saved.")
    except Exception as error:
        if storage_path.exists():
            storage_path.unlink()
        raise RuntimeError("Document metadata could not be saved.") from error

    record = dict(response.data[0])
    record.pop("extracted_text", None)
    record.pop("storage_path", None)
    if extracted["status"] == "completed":
        try:
            index_result = index_document_chunks(
                document_id,
                user_id,
                extracted["pages"],
            )
        except Exception as error:
            try:
                _update_document_status(
                    document_id,
                    user_id,
                    "index_failed",
                )
            except Exception:
                raise RuntimeError(
                    "Document indexing failed and its failure status "
                    "could not be saved."
                ) from error
            record["processing_status"] = "index_failed"
            record["chunk_count"] = 0
            record["message"] = (
                "The PDF text was saved, but semantic indexing failed."
            )
        else:
            try:
                _update_document_status(
                    document_id,
                    user_id,
                    "completed",
                )
            except Exception as error:
                raise RuntimeError(
                    "The document was indexed, but its completed status "
                    "could not be saved."
                ) from error
            record["processing_status"] = "completed"
            record["chunk_count"] = index_result["chunk_count"]
            record["message"] = "PDF indexed for semantic search."
    else:
        record["message"] = extracted["message"]
    return record


def list_documents(user_id: str) -> list[dict]:
    response = (
        supabase.table(DOCUMENT_TABLE)
        .select(
            "id,user_id,filename,file_size,page_count,"
            "processing_status,created_at,updated_at"
        )
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
    )
    return response.data or []


def get_document(user_id: str, document_id: str) -> dict:
    document = _owned_document(document_id, user_id)
    document.pop("extracted_text", None)
    document.pop("storage_path", None)
    return document


def get_document_text(user_id: str, document_id: str) -> dict:
    document = _owned_document(document_id, user_id)
    return {
        "id": document["id"],
        "filename": document["filename"],
        "page_count": document["page_count"],
        "processing_status": document["processing_status"],
        "extracted_text": document.get("extracted_text") or "",
    }


def delete_document(user_id: str, document_id: str) -> bool:
    document = _owned_document(document_id, user_id)
    storage_path_value = document.get("storage_path")

    try:
        (
            supabase.table(DOCUMENT_CHUNK_TABLE)
            .delete()
            .eq("document_id", document_id)
            .eq("user_id", user_id)
            .execute()
        )
    except Exception as error:
        raise RuntimeError("Document chunks could not be deleted.") from error

    response = (
        supabase.table(DOCUMENT_TABLE)
        .delete()
        .eq("id", document_id)
        .eq("user_id", user_id)
        .execute()
    )
    if not response.data:
        return False

    if storage_path_value:
        path = Path(storage_path_value)
        resolved_upload_dir = DOCUMENT_UPLOAD_DIR.resolve()
        resolved_path = path.resolve()
        if (
            resolved_path.is_relative_to(resolved_upload_dir)
            and resolved_path.exists()
        ):
            try:
                path.unlink()
            except Exception:
                pass
    return True


def get_document_context(user_id: str, document_id: str) -> dict:
    document = get_document_text(user_id, document_id)
    extracted_text = document["extracted_text"]
    if len(extracted_text) > MAX_CONTEXT_CHARS:
        extracted_text = (
            extracted_text[:MAX_CONTEXT_CHARS]
            + "\n[Context truncated for model limits.]"
        )
    return {
        **document,
        "extracted_text": extracted_text,
    }
