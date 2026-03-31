"""
ResumeParsingAgent — extracts text from PDF, DOCX, and TXT resume files.

Single responsibility: given raw file bytes and a filename, return extracted text.
"""

import io

from agents.base import BaseAgent


class ResumeParsingAgent(BaseAgent):
    """Extract text from resume files in various formats."""

    def execute(self, file_bytes: bytes, filename: str) -> str:
        """
        Parse a resume file and return extracted text.

        Supports: .pdf, .docx, .txt
        Raises ValueError for unsupported formats (.doc).
        """
        filename_lower = filename.lower()

        if filename_lower.endswith(".pdf"):
            return self._parse_pdf(file_bytes)
        elif filename_lower.endswith(".docx"):
            return self._parse_docx(file_bytes)
        elif filename_lower.endswith(".doc"):
            raise ValueError(
                "Legacy .doc format is not supported. "
                "Please save your resume as .docx (Word 2007+) and re-upload."
            )
        else:
            return self._parse_text(file_bytes)

    def _parse_pdf(self, file_bytes: bytes) -> str:
        """Extract text from a PDF file using PyPDF2."""
        from PyPDF2 import PdfReader

        reader = PdfReader(io.BytesIO(file_bytes))
        pages = [page.extract_text() or "" for page in reader.pages]
        text = "\n".join(pages).strip()

        if not text:
            self.logger.warning("PDF contained no extractable text (possibly scanned image)")

        return text

    def _parse_docx(self, file_bytes: bytes) -> str:
        """Extract text from a DOCX file using python-docx."""
        from docx import Document

        doc = Document(io.BytesIO(file_bytes))
        parts = []

        # Extract paragraphs
        for para in doc.paragraphs:
            text = para.text.strip()
            if text:
                parts.append(text)

        # Extract table content
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    parts.append(row_text)

        text = "\n".join(parts)

        if not text:
            self.logger.warning("DOCX contained no extractable text")

        return text

    def _parse_text(self, file_bytes: bytes) -> str:
        """Decode plain text with UTF-8 fallback."""
        return file_bytes.decode("utf-8", errors="replace").strip()
