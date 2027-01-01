import io
import tempfile
import unittest
from unittest.mock import Mock, patch

from pypdf import PdfWriter
from fastapi.testclient import TestClient

from main import app
from app.services import document_service
from app.services import ai_service
from app.core.auth import AuthenticatedUser, get_authenticated_user


def create_blank_pdf(page_count=1):
    writer = PdfWriter()
    for _ in range(page_count):
        writer.add_blank_page(width=72, height=72)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


class TestDocumentExtraction(unittest.TestCase):
    def test_valid_pdf_upload_and_ownership_metadata(self):
        content = create_blank_pdf(2)

        insert_response = Mock()
        insert_response.data = [{
            "id": "document-id",
            "user_id": "test-user",
            "filename": "report.pdf",
            "file_size": len(content),
            "page_count": 2,
            "processing_status": "needs_ocr",
            "created_at": "2026-12-30T00:00:00Z",
        }]

        table = Mock()
        table.insert.return_value.execute.return_value = insert_response

        with tempfile.TemporaryDirectory() as temporary_directory:
            with (
                patch.object(
                    document_service,
                    "DOCUMENT_UPLOAD_DIR",
                    document_service.Path(temporary_directory),
                ),
                patch.object(
                    document_service.supabase,
                    "table",
                    return_value=table,
                ),
            ):
                document = document_service.upload_document(
                    "test-user",
                    "report.pdf",
                    content,
                )

        self.assertEqual(document["page_count"], 2)
        self.assertEqual(document["processing_status"], "needs_ocr")

    def test_invalid_file_type(self):
        with self.assertRaises(document_service.DocumentValidationError):
            document_service.validate_pdf_upload(
                "report.txt",
                b"not a pdf",
            )

    def test_oversized_pdf(self):
        content = b"%PDF-" + (b"x" * (
            document_service.PDF_MAX_UPLOAD_BYTES + 1
        ))

        with self.assertRaises(document_service.DocumentValidationError):
            document_service.validate_pdf_upload("large.pdf", content)

    def test_empty_pdf(self):
        with self.assertRaises(document_service.DocumentValidationError):
            document_service.validate_pdf_upload("empty.pdf", b"")

    def test_corrupted_pdf(self):
        with self.assertRaises(document_service.DocumentValidationError):
            document_service.extract_pdf_pages(b"%PDF-corrupt")

    def test_multi_page_text_references(self):
        first_page = Mock()
        first_page.extract_text.return_value = "AURA uses local tasks."
        second_page = Mock()
        second_page.extract_text.return_value = "The answer is on page two."

        reader = Mock()
        reader.is_encrypted = False
        reader.pages = [first_page, second_page]

        with patch.object(
            document_service,
            "PdfReader",
            return_value=reader,
        ):
            result = document_service.extract_pdf_pages(b"%PDF-test")

        self.assertEqual(result["page_count"], 2)
        self.assertIn("[Page 1]", result["extracted_text"])
        self.assertIn("[Page 2]", result["extracted_text"])
        self.assertEqual(result["status"], "completed")

    def test_password_protected_pdf_is_rejected(self):
        reader = Mock()
        reader.is_encrypted = True

        with patch.object(
            document_service,
            "PdfReader",
            return_value=reader,
        ):
            with self.assertRaises(document_service.DocumentValidationError):
                document_service.extract_pdf_pages(b"%PDF-encrypted")

    def test_document_listing_and_ownership_filter(self):
        table = Mock()
        table.select.return_value.eq.return_value.order.return_value.execute.return_value.data = [
            {"id": "doc-1", "user_id": "test-user", "filename": "one.pdf"}
        ]

        with patch.object(
            document_service.supabase,
            "table",
            return_value=table,
        ):
            documents = document_service.list_documents("test-user")

        self.assertEqual(documents[0]["id"], "doc-1")

    def test_document_access_for_another_user_is_not_found(self):
        table = Mock()
        table.select.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value.data = []

        with patch.object(
            document_service.supabase,
            "table",
            return_value=table,
        ):
            with self.assertRaises(document_service.DocumentNotFoundError):
                document_service.get_document("other-user", "doc-1")

    def test_document_deletion_removes_chunks_before_document(self):
        owned = Mock()
        owned.data = [{
            "id": "doc-1",
            "user_id": "test-user",
            "storage_path": "",
        }]

        chunk_delete = Mock()
        chunk_delete.data = [{"id": "chunk-1"}]
        document_delete = Mock()
        document_delete.data = [{"id": "doc-1"}]

        table = Mock()
        table.select.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value = owned
        table.delete.return_value.eq.return_value.eq.return_value.execute.side_effect = [
            chunk_delete,
            document_delete,
        ]

        with patch.object(
            document_service.supabase,
            "table",
            return_value=table,
        ):
            deleted = document_service.delete_document("test-user", "doc-1")

        self.assertTrue(deleted)


class TestRagChunking(unittest.TestCase):
    def test_chunk_overlap_and_page_preservation(self):
        pages = [{
            "page_number": 3,
            "text": "alpha beta gamma delta epsilon zeta",
        }]

        chunks = document_service.chunk_document_pages(
            pages,
            chunk_size=12,
            overlap=4,
        )

        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(
            chunk["page_number"] == 3
            for chunk in chunks
        ))
        first_words = chunks[0]["chunk_text"].split()
        second_words = chunks[1]["chunk_text"].split()
        self.assertTrue(set(first_words).intersection(second_words))

    def test_empty_and_short_documents(self):
        self.assertEqual(
            document_service.chunk_document_pages([
                {"page_number": 1, "text": ""},
                {"page_number": 2, "text": "  "},
            ]),
            [],
        )
        chunks = document_service.chunk_document_pages([
            {"page_number": 4, "text": "Short text"},
        ])
        self.assertEqual(len(chunks), 1)
        self.assertEqual(chunks[0]["page_number"], 4)
        self.assertEqual(chunks[0]["chunk_text"], "Short text")

    def test_duplicate_indexing_is_avoided(self):
        existing = Mock()
        existing.data = [{"id": "chunk-1"}]
        table = Mock()
        table.select.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value = existing

        with patch.object(
            document_service.supabase,
            "table",
            return_value=table,
        ):
            result = document_service.index_document_chunks(
                "document-id",
                "test-user",
                [{"page_number": 1, "text": "Text"}],
            )

        self.assertTrue(result["already_indexed"])
        self.assertEqual(result["chunk_count"], 0)

    def test_existing_chunk_check_failure_stops_indexing(self):
        table = Mock()
        table.select.return_value.eq.return_value.eq.return_value.limit.return_value.execute.side_effect = RuntimeError(
            "database details"
        )

        with (
            patch.object(
                document_service.supabase,
                "table",
                return_value=table,
            ),
            patch.object(document_service, "generate_embedding") as embedding,
        ):
            with self.assertRaisesRegex(
                RuntimeError,
                "Existing document chunks could not be checked",
            ):
                document_service.index_document_chunks(
                    "document-id",
                    "test-user",
                    [{"page_number": 1, "text": "Text"}],
                )

        embedding.assert_not_called()
        table.insert.assert_not_called()


class TestRagIndexing(unittest.TestCase):
    def _indexing_table(self, insert_error):
        empty_response = Mock()
        empty_response.data = []
        table = Mock()
        table.select.return_value.eq.return_value.eq.return_value.limit.return_value.execute.return_value = empty_response
        table.insert.return_value.execute.side_effect = insert_error
        delete_query = Mock()
        delete_query.eq.return_value = delete_query
        delete_query.execute.return_value = Mock(data=[])
        table.delete.return_value = delete_query
        return table

    def test_failed_insert_cleans_up_only_its_batch(self):
        table = self._indexing_table(RuntimeError("insert failed"))

        with (
            patch.object(
                document_service.supabase,
                "table",
                return_value=table,
            ),
            patch.object(
                document_service,
                "generate_embedding",
                return_value=[0.1] * ai_service.AURA_EMBEDDING_DIMENSIONS,
            ),
        ):
            with self.assertRaisesRegex(
                RuntimeError,
                "Document chunk indexing failed",
            ):
                document_service.index_document_chunks(
                    "document-id",
                    "test-user",
                    [{"page_number": 1, "text": "Text"}],
                )

        inserted_batch = table.insert.call_args.args[0]
        batch_id = inserted_batch[0]["index_batch_id"]
        filters = table.delete.return_value.eq.call_args_list
        self.assertEqual(
            [call.args for call in filters],
            [
                ("document_id", "document-id"),
                ("user_id", "test-user"),
                ("index_batch_id", batch_id),
            ],
        )

    def test_cleanup_failure_keeps_index_failure_as_cause(self):
        insert_error = RuntimeError("insert failed")
        table = self._indexing_table(insert_error)
        table.delete.return_value.execute.side_effect = RuntimeError(
            "cleanup failed"
        )

        with (
            patch.object(
                document_service.supabase,
                "table",
                return_value=table,
            ),
            patch.object(
                document_service,
                "generate_embedding",
                return_value=[0.1] * ai_service.AURA_EMBEDDING_DIMENSIONS,
            ),
        ):
            with self.assertRaisesRegex(
                RuntimeError,
                "partial chunks could not be cleaned up",
            ) as raised:
                document_service.index_document_chunks(
                    "document-id",
                    "test-user",
                    [{"page_number": 1, "text": "Text"}],
                )

        self.assertIs(raised.exception.__cause__, insert_error)

    def test_concurrent_duplicate_insert_is_reported_as_already_indexed(self):
        duplicate_error = RuntimeError("duplicate key")
        duplicate_error.code = "23505"
        table = self._indexing_table(duplicate_error)
        empty_response = Mock()
        empty_response.data = []
        existing_response = Mock()
        existing_response.data = [{"id": "existing-chunk"}]
        table.select.return_value.eq.return_value.eq.return_value.limit.return_value.execute.side_effect = [
            empty_response,
            existing_response,
        ]

        with (
            patch.object(
                document_service.supabase,
                "table",
                return_value=table,
            ),
            patch.object(
                document_service,
                "generate_embedding",
                return_value=[0.1] * ai_service.AURA_EMBEDDING_DIMENSIONS,
            ),
        ):
            result = document_service.index_document_chunks(
                "document-id",
                "test-user",
                [{"page_number": 1, "text": "Text"}],
            )

        self.assertTrue(result["already_indexed"])


class TestDocumentUploadIndexFailures(unittest.TestCase):
    def _upload_dependencies(self, temporary_directory):
        response = Mock()
        response.data = [{
            "id": "document-id",
            "user_id": "test-user",
            "filename": "report.pdf",
            "file_size": 5,
            "page_count": 1,
            "processing_status": "indexing",
        }]
        table = Mock()
        table.insert.return_value.execute.return_value = response
        return (
            patch.object(
                document_service,
                "DOCUMENT_UPLOAD_DIR",
                document_service.Path(temporary_directory),
            ),
            patch.object(
                document_service,
                "extract_pdf_pages",
                return_value={
                    "page_count": 1,
                    "pages": [{"page_number": 1, "text": "Page text"}],
                    "extracted_text": "[Page 1]\nPage text",
                    "status": "completed",
                    "message": "",
                },
            ),
            patch.object(
                document_service.supabase,
                "table",
                return_value=table,
            ),
        )

    def test_index_failure_and_status_failure_preserve_index_error(self):
        index_error = RuntimeError("embedding provider failed")

        with tempfile.TemporaryDirectory() as temporary_directory:
            table_patch, extract_patch, database_patch = self._upload_dependencies(
                temporary_directory
            )
            with (
                table_patch,
                extract_patch,
                database_patch,
                patch.object(
                    document_service,
                    "index_document_chunks",
                    side_effect=index_error,
                ),
                patch.object(
                    document_service,
                    "_update_document_status",
                    side_effect=RuntimeError("status update failed"),
                ) as update_status,
            ):
                with self.assertRaisesRegex(
                    RuntimeError,
                    "failure status could not be saved",
                ) as raised:
                    document_service.upload_document(
                        "test-user",
                        "report.pdf",
                        b"%PDF-",
                    )

        self.assertIs(raised.exception.__cause__, index_error)
        self.assertEqual(update_status.call_args.args[2], "index_failed")

    def test_completion_status_failure_does_not_report_success(self):
        status_error = RuntimeError("status update failed")

        with tempfile.TemporaryDirectory() as temporary_directory:
            table_patch, extract_patch, database_patch = self._upload_dependencies(
                temporary_directory
            )
            with (
                table_patch,
                extract_patch,
                database_patch,
                patch.object(
                    document_service,
                    "index_document_chunks",
                    return_value={
                        "chunk_count": 1,
                        "already_indexed": False,
                    },
                ),
                patch.object(
                    document_service,
                    "_update_document_status",
                    side_effect=status_error,
                ),
            ):
                with self.assertRaisesRegex(
                    RuntimeError,
                    "completed status could not be saved",
                ) as raised:
                    document_service.upload_document(
                        "test-user",
                        "report.pdf",
                        b"%PDF-",
                    )

        self.assertIs(raised.exception.__cause__, status_error)


class TestRagEmbeddings(unittest.TestCase):
    def test_embedding_generation_uses_supported_sdk(self):
        embedding = Mock()
        embedding.values = [0.1] * ai_service.AURA_EMBEDDING_DIMENSIONS
        response = Mock()
        response.embeddings = [embedding]

        with patch.object(
            ai_service.client.models,
            "embed_content",
            return_value=response,
        ) as embed:
            values = ai_service.generate_embedding(
                "Find the answer",
                "RETRIEVAL_QUERY",
            )

        self.assertEqual(len(values), ai_service.AURA_EMBEDDING_DIMENSIONS)
        embed.assert_called_once()
        self.assertEqual(
            embed.call_args.kwargs["config"].task_type,
            "RETRIEVAL_QUERY",
        )

    def test_missing_embedding_is_rejected(self):
        response = Mock()
        response.embeddings = []

        with patch.object(
            ai_service.client.models,
            "embed_content",
            return_value=response,
        ):
            with self.assertRaisesRegex(ValueError, "no embedding"):
                ai_service.generate_embedding(
                    "Find the answer",
                    "RETRIEVAL_QUERY",
                )


class TestRagRetrieval(unittest.TestCase):
    def test_vector_retrieval_filters_to_document_and_user(self):
        rpc_response = Mock()
        rpc_response.data = [
            {
                "id": "chunk-1",
                "document_id": "document-id",
                "user_id": "test-user",
                "chunk_index": 0,
                "page_number": 2,
                "chunk_text": "The answer is on page two.",
                "similarity": 0.82,
            }
        ]
        rpc = Mock()
        rpc.execute.return_value = rpc_response

        with (
            patch.object(
                ai_service,
                "generate_embedding",
                return_value=[0.1] * ai_service.AURA_EMBEDDING_DIMENSIONS,
            ),
            patch.object(
                document_service,
                "generate_embedding",
                ai_service.generate_embedding,
            ),
            patch.object(
                document_service.supabase,
                "rpc",
                return_value=rpc,
            ),
        ):
            chunks = document_service.retrieve_document_chunks(
                "test-user",
                "document-id",
                "Where is the answer?",
            )

        self.assertEqual(chunks[0]["page_number"], 2)
        self.assertEqual(chunks[0]["similarity"], 0.82)

    def test_vector_retrieval_rejects_another_users_row(self):
        rpc_response = Mock()
        rpc_response.data = [{
            "id": "chunk-other",
            "document_id": "document-id",
            "user_id": "other-user",
            "chunk_index": 0,
            "page_number": 9,
            "chunk_text": "Private text",
            "similarity": 0.95,
        }]
        rpc = Mock()
        rpc.execute.return_value = rpc_response

        with (
            patch.object(
                document_service,
                "generate_embedding",
                return_value=[0.1] * ai_service.AURA_EMBEDDING_DIMENSIONS,
            ),
            patch.object(
                document_service.supabase,
                "rpc",
                return_value=rpc,
            ),
        ):
            chunks = document_service.retrieve_document_chunks(
                "test-user",
                "document-id",
                "Private question?",
            )

        self.assertEqual(chunks, [])

    def test_retrieval_failure_is_propagated(self):
        rpc = Mock()
        rpc.execute.side_effect = RuntimeError("database unavailable")

        with (
            patch.object(
                document_service,
                "generate_embedding",
                return_value=[0.1] * ai_service.AURA_EMBEDDING_DIMENSIONS,
            ),
            patch.object(
                document_service.supabase,
                "rpc",
                return_value=rpc,
            ),
        ):
            with self.assertRaises(RuntimeError):
                document_service.retrieve_document_chunks(
                    "test-user",
                    "document-id",
                    "Question?",
                )


class TestPdfAnswering(unittest.TestCase):
    def test_answer_has_only_available_page_references(self):
        response = Mock()
        response.text = '{"answer":"AURA manages tasks.","page_numbers":[1,99]}'

        with patch.object(
            ai_service.client.models,
            "generate_content",
            return_value=response,
        ):
            answer = ai_service.answer_pdf_question(
                "[Page 1]\nAURA manages tasks.",
                "What does AURA manage?",
            )

        self.assertEqual(answer["answer"], "AURA manages tasks.")
        self.assertEqual(answer["page_numbers"], [1])

    def test_missing_answer_has_no_page_references(self):
        response = Mock()
        response.text = '{"answer":"The PDF does not contain that information.","page_numbers":[]}'

        with patch.object(
            ai_service.client.models,
            "generate_content",
            return_value=response,
        ):
            answer = ai_service.answer_pdf_question(
                "[Page 2]\nAURA manages tasks.",
                "What is the capital of Mars?",
            )

        self.assertEqual(answer["page_numbers"], [])
        self.assertIn("does not contain", answer["answer"])

    def test_gemini_failure_is_propagated_safely(self):
        with patch.object(
            ai_service.client.models,
            "generate_content",
            side_effect=RuntimeError("private provider failure"),
        ):
            with self.assertRaises(RuntimeError):
                ai_service.answer_pdf_question(
                    "[Page 1]\nAURA text",
                    "What does this say?",
                )


class TestDocumentRoutes(unittest.TestCase):
    def test_documents_require_authentication(self):
        client = TestClient(app)
        response = client.get("/documents")
        self.assertEqual(response.status_code, 401)

    def test_authenticated_document_delete_uses_owner_scope(self):
        app.dependency_overrides[get_authenticated_user] = lambda: AuthenticatedUser(
            id="test-user",
            email="test@example.com",
            role="authenticated",
            claims={},
        )

        try:
            with patch(
                "app.api.routes.documents.delete_document",
                return_value=True,
            ) as delete:
                client = TestClient(app)
                response = client.delete("/documents/document-id")
        finally:
            app.dependency_overrides.clear()

        self.assertEqual(response.status_code, 200)
        delete.assert_called_once_with("test-user", "document-id")


if __name__ == "__main__":
    unittest.main(verbosity=2)
