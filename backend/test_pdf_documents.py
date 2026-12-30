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
