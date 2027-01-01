import logging

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
)

from app.core.auth import AuthenticatedUser, get_authenticated_user
from app.core.config import (
    PDF_MAX_UPLOAD_BYTES,
    AURA_RAG_TOP_K,
    AURA_RAG_SIMILARITY_THRESHOLD,
)
from app.schemas.document import DocumentQuestionRequest
from app.services.ai_service import answer_pdf_question
from app.services.document_service import (
    DocumentNotFoundError,
    DocumentValidationError,
    delete_document,
    get_document,
    get_document_context,
    get_document_text,
    list_documents,
    upload_document,
    retrieve_document_chunks,
)


router = APIRouter(prefix="/documents", tags=["Documents"])
logger = logging.getLogger(__name__)


@router.post("/upload")
async def upload_pdf(
    file: UploadFile = File(...),
    user: AuthenticatedUser = Depends(get_authenticated_user),
):
    try:
        content = await file.read(PDF_MAX_UPLOAD_BYTES + 1)
        document = upload_document(
            user_id=user.id,
            filename=file.filename or "",
            content=content,
        )
        return {
            "message": "PDF uploaded successfully.",
            "document": document,
        }
    except DocumentValidationError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception as error:
        logger.error(
            "PDF upload failed",
            extra={"error_type": type(error).__name__},
        )
        raise HTTPException(
            status_code=502,
            detail="The PDF could not be uploaded.",
        ) from error


@router.get("")
def get_documents(
    user: AuthenticatedUser = Depends(get_authenticated_user),
):
    try:
        documents = list_documents(user.id)
        return {"documents": documents, "count": len(documents)}
    except Exception as error:
        logger.error(
            "Document list failed",
            extra={"error_type": type(error).__name__},
        )
        raise HTTPException(
            status_code=502,
            detail="Could not fetch documents.",
        ) from error


@router.get("/{document_id}")
def retrieve_document(
    document_id: str,
    user: AuthenticatedUser = Depends(get_authenticated_user),
):
    try:
        return get_document(user.id, document_id)
    except DocumentNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except Exception as error:
        logger.error(
            "Document retrieval failed",
            extra={"error_type": type(error).__name__},
        )
        raise HTTPException(
            status_code=502,
            detail="Could not retrieve the document.",
        ) from error


@router.get("/{document_id}/text")
def retrieve_document_text(
    document_id: str,
    user: AuthenticatedUser = Depends(get_authenticated_user),
):
    try:
        return get_document_text(user.id, document_id)
    except DocumentNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except Exception as error:
        logger.error(
            "Document text retrieval failed",
            extra={"error_type": type(error).__name__},
        )
        raise HTTPException(
            status_code=502,
            detail="Could not retrieve the document text.",
        ) from error


@router.post("/{document_id}/question")
def ask_document_question(
    document_id: str,
    request: DocumentQuestionRequest,
    user: AuthenticatedUser = Depends(get_authenticated_user),
):
    try:
        document = get_document_context(user.id, document_id)

        if document["processing_status"] == "needs_ocr":
            raise HTTPException(
                status_code=422,
                detail=(
                    "No readable text was found. OCR is not available "
                    "for scanned PDFs."
                ),
            )

        if document["processing_status"] in {"index_failed", "indexing"}:
            raise HTTPException(
                status_code=422,
                detail=(
                    "The PDF semantic index is not ready. "
                    "Refresh the document or upload it again."
                ),
            )

        if not document["extracted_text"].strip():
            raise HTTPException(
                status_code=422,
                detail="The PDF has no extracted text to answer from.",
            )

        top_k = request.top_k or AURA_RAG_TOP_K
        threshold = (
            request.similarity_threshold
            if request.similarity_threshold is not None
            else AURA_RAG_SIMILARITY_THRESHOLD
        )
        chunks = retrieve_document_chunks(
            user.id,
            document_id,
            request.question,
            top_k=top_k,
            similarity_threshold=threshold,
        )
        if not chunks:
            return {
                "document_id": document_id,
                "filename": document["filename"],
                "question": request.question,
                "answer": (
                    "Sufficient information was not found in this PDF "
                    "to answer that question."
                ),
                "page_numbers": [],
                "sources": [],
                "retrieved_count": 0,
                "sufficient_context": False,
            }

        retrieved_context = "\n\n".join(
            f"[Page {chunk['page_number']}]\n{chunk['chunk_text']}"
            for chunk in chunks
        )
        answer = answer_pdf_question(retrieved_context, request.question)
        sources = []
        source_pages = set()
        for chunk in chunks:
            if (
                chunk["page_number"] in answer["page_numbers"]
                and chunk["page_number"] not in source_pages
            ):
                sources.append({
                    "page_number": chunk["page_number"],
                    "similarity": chunk["similarity"],
                })
                source_pages.add(chunk["page_number"])

        return {
            "document_id": document_id,
            "filename": document["filename"],
            "question": request.question,
            "answer": answer["answer"],
            "page_numbers": answer["page_numbers"],
            "sources": sources,
            "retrieved_count": len(chunks),
            "sufficient_context": bool(answer["page_numbers"]),
        }
    except HTTPException:
        raise
    except DocumentNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except Exception as error:
        logger.error(
            "PDF question failed",
            extra={"error_type": type(error).__name__},
        )
        raise HTTPException(
            status_code=502,
            detail="The PDF question could not be answered.",
        ) from error


@router.delete("/{document_id}")
def remove_document(
    document_id: str,
    user: AuthenticatedUser = Depends(get_authenticated_user),
):
    try:
        deleted = delete_document(user.id, document_id)
        if not deleted:
            raise HTTPException(
                status_code=404,
                detail="Document not found.",
            )
        return {
            "message": "Document deleted.",
            "document_id": document_id,
        }
    except HTTPException:
        raise
    except DocumentNotFoundError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except Exception as error:
        logger.error(
            "Document deletion failed",
            extra={"error_type": type(error).__name__},
        )
        raise HTTPException(
            status_code=502,
            detail="The document could not be deleted.",
        ) from error
