import io
import unittest
from unittest.mock import patch

from docx import Document
from fastapi import HTTPException
from pypdf import PdfWriter

from app.services.documents import extract_pages, index_document, split_text, validate_document_content
from app.settings import settings


class DocumentParsingTests(unittest.TestCase):
    def test_chunking_keeps_all_text_and_returns_no_empty_chunks(self):
        source = "one two three four five six seven eight nine ten"
        with patch.multiple(settings, chunk_size=12, chunk_overlap=3):
            chunks = split_text(source)
        self.assertTrue(chunks)
        combined = " ".join(chunks)
        for word in source.split():
            self.assertIn(word, combined)
        self.assertTrue(all(chunk.strip() for chunk in chunks))

    def test_docx_extracts_paragraphs_and_table_text(self):
        document = Document()
        document.add_paragraph("Manager approval is required.")
        table = document.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "Department"
        table.cell(0, 1).text = "Security"
        content = io.BytesIO()
        document.save(content)
        text = extract_pages("policy.docx", content.getvalue())[0][0]
        self.assertIn("Manager approval is required", text)
        self.assertIn("Department | Security", text)

    def test_text_upload_rejects_non_utf8_content(self):
        with self.assertRaises(HTTPException) as raised:
            validate_document_content("policy.txt", b"\xff\xfe")
        self.assertEqual(raised.exception.status_code, 422)

    def test_scanned_or_empty_pdf_fails_with_clear_no_text_error(self):
        writer = PdfWriter()
        writer.add_blank_page(width=72, height=72)
        content = io.BytesIO()
        writer.write(content)
        with self.assertRaises(HTTPException) as raised:
            index_document("blank.pdf", content.getvalue(), None)
        self.assertEqual(raised.exception.status_code, 422)
        self.assertIn("OCR", raised.exception.detail)

    def test_pdf_page_count_limit_is_enforced_before_extraction(self):
        writer = PdfWriter()
        writer.add_blank_page(width=72, height=72)
        writer.add_blank_page(width=72, height=72)
        content = io.BytesIO()
        writer.write(content)
        with patch.object(settings, "max_document_pages", 1):
            with self.assertRaises(HTTPException) as raised:
                extract_pages("large.pdf", content.getvalue())
        self.assertEqual(raised.exception.status_code, 413)


if __name__ == "__main__":
    unittest.main()
