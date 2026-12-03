"""
PDF Analyzer Module
Provides text extraction, analysis, and summarization capabilities for PDF files.

Supports multiple extraction backends (pypdf, pdfplumber, pymupdf) and
comprehensive text analysis including readability scoring, keyword extraction,
language detection, and extractive summarization.
"""

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Any

from shared.exceptions import PDFExtractionError, PDFMetadataError, TextAnalysisError, ValidationError
from shared.logging import get_logger, LoggerMixin
from shared.text import (
    get_text_stats,
    extract_keywords,
    calculate_readability,
    detect_language,
    summarize_text,
    TextStats,
)
from shared.config import get_settings


logger = get_logger(__name__)


@dataclass
class PDFMetadata:
    """Metadata extracted from a PDF file."""

    filename: str
    file_size: int
    page_count: int
    author: Optional[str] = None
    title: Optional[str] = None
    subject: Optional[str] = None
    creator: Optional[str] = None
    producer: Optional[str] = None
    creation_date: Optional[str] = None
    modification_date: Optional[str] = None
    extraction_date: str = ""

    def __post_init__(self) -> None:
        if not self.extraction_date:
            from datetime import datetime
            self.extraction_date = datetime.now().isoformat()

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "filename": self.filename,
            "file_size": self.file_size,
            "page_count": self.page_count,
            "author": self.author,
            "title": self.title,
            "subject": self.subject,
            "creator": self.creator,
            "producer": self.producer,
            "creation_date": self.creation_date,
            "modification_date": self.modification_date,
            "extraction_date": self.extraction_date,
        }


@dataclass
class TextAnalysis:
    """Analysis results for extracted text."""

    total_characters: int
    total_words: int
    total_sentences: int
    total_paragraphs: int
    avg_words_per_sentence: float
    avg_sentences_per_paragraph: float
    language: str = "unknown"
    readability_score: float = 0.0
    top_keywords: List[str] = None
    word_frequency: Dict[str, int] = None

    def __post_init__(self) -> None:
        if self.top_keywords is None:
            self.top_keywords = []
        if self.word_frequency is None:
            self.word_frequency = {}

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "total_characters": self.total_characters,
            "total_words": self.total_words,
            "total_sentences": self.total_sentences,
            "total_paragraphs": self.total_paragraphs,
            "avg_words_per_sentence": self.avg_words_per_sentence,
            "avg_sentences_per_paragraph": self.avg_sentences_per_paragraph,
            "language": self.language,
            "readability_score": self.readability_score,
            "top_keywords": self.top_keywords,
            "word_frequency": self.word_frequency,
        }


class PDFAnalyzer(LoggerMixin):
    """
    Professional PDF text extraction and analysis tool.

    Supports multiple extraction backends and comprehensive text analysis.

    Attributes:
        backend: The extraction backend to use ('pypdf', 'pdfplumber', 'pymupdf')
        settings: Application settings instance
    """

    SUPPORTED_BACKENDS = ("pypdf", "pdfplumber", "pymupdf")

    def __init__(self, backend: str = "pypdf") -> None:
        """
        Initialize PDF Analyzer.

        Args:
            backend: Extraction backend ('pypdf', 'pdfplumber', 'pymupdf')

        Raises:
            ValidationError: If backend is not supported
            PDFExtractionError: If backend dependencies are not installed
        """
        self.settings = get_settings()
        self.backend = self._validate_backend(backend)
        self._extractor: Optional[str] = None
        self._initialize_backend()

    def _validate_backend(self, backend: str) -> str:
        """Validate and normalize backend name."""
        backend = backend.lower().strip()
        if backend not in self.SUPPORTED_BACKENDS:
            raise ValidationError(
                f"Unsupported backend: {backend}. "
                f"Supported backends: {', '.join(self.SUPPORTED_BACKENDS)}",
                field="backend",
                value=backend,
            )
        return backend

    def _initialize_backend(self) -> None:
        """Initialize the selected extraction backend."""
        try:
            if self.backend == "pypdf":
                from pypdf import PdfReader  # noqa: F401
                self._extractor = "pypdf"
            elif self.backend == "pdfplumber":
                import pdfplumber  # noqa: F401
                self._extractor = "pdfplumber"
            elif self.backend == "pymupdf":
                import fitz  # noqa: F401
                self._extractor = "pymupdf"
            self.logger.info("Initialized PDF analyzer with backend: %s", self._extractor)
        except ImportError as e:
            raise PDFExtractionError(
                f"Backend '{self.backend}' not available. Install required package.",
                backend=self.backend,
                cause=e,
            ) from e

    def extract_text(self, pdf_path: str) -> str:
        """
        Extract text from a PDF file.

        Args:
            pdf_path: Path to the PDF file

        Returns:
            Extracted text as string

        Raises:
            PDFExtractionError: If extraction fails
            FileNotFoundError: If PDF file does not exist
        """
        path = Path(pdf_path)
        if not path.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")

        if not path.is_file():
            raise ValidationError(
                f"Path is not a file: {pdf_path}",
                field="pdf_path",
                value=str(path),
            )

        self.logger.info("Extracting text from %s using %s", path.name, self._extractor)

        try:
            if self._extractor == "pypdf":
                return self._extract_with_pypdf(path)
            elif self._extractor == "pdfplumber":
                return self._extract_with_pdfplumber(path)
            elif self._extractor == "pymupdf":
                return self._extract_with_pymupdf(path)
        except Exception as e:
            self.logger.exception("Text extraction failed for %s", path.name)
            raise PDFExtractionError(
                f"Failed to extract text from {path.name}",
                file_path=str(path),
                backend=self._extractor,
                cause=e,
            ) from e

    def _extract_with_pypdf(self, path: Path) -> str:
        """Extract text using pypdf."""
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        text_parts = []
        for page_num, page in enumerate(reader.pages, 1):
            try:
                text = page.extract_text()
                if text and text.strip():
                    text_parts.append(text.strip())
            except Exception as e:
                self.logger.warning("Failed to extract page %d: %s", page_num, e)
        return "\n\n".join(text_parts)

    def _extract_with_pdfplumber(self, path: Path) -> str:
        """Extract text using pdfplumber."""
        import pdfplumber

        text_parts = []
        with pdfplumber.open(str(path)) as pdf:
            for page_num, page in enumerate(pdf.pages, 1):
                try:
                    text = page.extract_text()
                    if text and text.strip():
                        text_parts.append(text.strip())
                except Exception as e:
                    self.logger.warning("Failed to extract page %d: %s", page_num, e)
        return "\n\n".join(text_parts)

    def _extract_with_pymupdf(self, path: Path) -> str:
        """Extract text using PyMuPDF."""
        import fitz

        text_parts = []
        doc = fitz.open(str(path))
        try:
            for page_num, page in enumerate(doc, 1):
                try:
                    text = page.get_text()
                    if text and text.strip():
                        text_parts.append(text.strip())
                except Exception as e:
                    self.logger.warning("Failed to extract page %d: %s", page_num, e)
        finally:
            doc.close()
        return "\n\n".join(text_parts)

    def extract_metadata(self, pdf_path: str) -> PDFMetadata:
        """
        Extract metadata from a PDF file.

        Args:
            pdf_path: Path to the PDF file

        Returns:
            PDFMetadata object

        Raises:
            PDFMetadataError: If metadata extraction fails
            FileNotFoundError: If PDF file does not exist
        """
        path = Path(pdf_path)
        if not path.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")

        self.logger.info("Extracting metadata from %s using %s", path.name, self._extractor)

        try:
            if self._extractor == "pypdf":
                return self._extract_metadata_pypdf(path)
            elif self._extractor == "pdfplumber":
                return self._extract_metadata_pdfplumber(path)
            elif self._extractor == "pymupdf":
                return self._extract_metadata_pymupdf(path)
        except Exception as e:
            self.logger.exception("Metadata extraction failed for %s", path.name)
            raise PDFMetadataError(
                f"Failed to extract metadata from {path.name}",
                file_path=str(path),
                backend=self._extractor,
                cause=e,
            ) from e

    def _extract_metadata_pypdf(self, path: Path) -> PDFMetadata:
        """Extract metadata using pypdf."""
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        meta = reader.metadata or {}

        return PDFMetadata(
            filename=path.name,
            file_size=path.stat().st_size,
            page_count=len(reader.pages),
            author=meta.get("/Author"),
            title=meta.get("/Title"),
            subject=meta.get("/Subject"),
            creator=meta.get("/Creator"),
            producer=meta.get("/Producer"),
            creation_date=meta.get("/CreationDate"),
            modification_date=meta.get("/ModDate"),
        )

    def _extract_metadata_pdfplumber(self, path: Path) -> PDFMetadata:
        """Extract metadata using pdfplumber."""
        import pdfplumber

        with pdfplumber.open(str(path)) as pdf:
            meta = pdf.metadata or {}
            return PDFMetadata(
                filename=path.name,
                file_size=path.stat().st_size,
                page_count=len(pdf.pages),
                author=meta.get("Author"),
                title=meta.get("Title"),
                subject=meta.get("Subject"),
                creator=meta.get("Creator"),
                producer=meta.get("Producer"),
                creation_date=meta.get("CreationDate"),
                modification_date=meta.get("ModDate"),
            )

    def _extract_metadata_pymupdf(self, path: Path) -> PDFMetadata:
        """Extract metadata using PyMuPDF."""
        import fitz

        doc = fitz.open(str(path))
        try:
            meta = doc.metadata
            page_count = len(doc)
        finally:
            doc.close()

        return PDFMetadata(
            filename=path.name,
            file_size=path.stat().st_size,
            page_count=page_count,
            author=meta.get("author"),
            title=meta.get("title"),
            subject=meta.get("subject"),
            creator=meta.get("creator"),
            producer=meta.get("producer"),
            creation_date=meta.get("creationDate"),
            modification_date=meta.get("modDate"),
        )

    def analyze_text(self, text: str) -> TextAnalysis:
        """
        Perform comprehensive text analysis.

        Args:
            text: Text to analyze

        Returns:
            TextAnalysis object

        Raises:
            TextAnalysisError: If analysis fails
        """
        if not text or not text.strip():
            self.logger.warning("Empty text provided for analysis")
            return TextAnalysis(
                total_characters=0,
                total_words=0,
                total_sentences=0,
                total_paragraphs=0,
                avg_words_per_sentence=0.0,
                avg_sentences_per_paragraph=0.0,
            )

        try:
            # Get basic stats using shared utility
            stats = get_text_stats(text)

            # Extract keywords
            top_keywords = extract_keywords(text, top_n=10)

            # Calculate readability
            readability_score = calculate_readability(text)

            # Detect language
            language = detect_language(text)

            # Build word frequency (excluding stop words)
            from shared.text import STOP_WORDS_EN, STOP_WORDS_FA
            stop_words = STOP_WORDS_FA if language == "fa" else STOP_WORDS_EN
            words = re.findall(r"\b\w+\b", text.lower())
            word_freq: Dict[str, int] = {}
            for word in words:
                if word not in stop_words and len(word) > 2:
                    word_freq[word] = word_freq.get(word, 0) + 1

            return TextAnalysis(
                total_characters=stats.character_count,
                total_words=stats.word_count,
                total_sentences=stats.sentence_count,
                total_paragraphs=stats.paragraph_count,
                avg_words_per_sentence=stats.avg_words_per_sentence,
                avg_sentences_per_paragraph=stats.avg_sentences_per_paragraph,
                language=language,
                readability_score=readability_score,
                top_keywords=top_keywords,
                word_frequency=word_freq,
            )
        except Exception as e:
            self.logger.exception("Text analysis failed")
            raise TextAnalysisError(
                "Failed to analyze text",
                text_length=len(text),
                cause=e,
            ) from e

    def analyze_pdf(self, pdf_path: str) -> Dict[str, Any]:
        """
        Complete PDF analysis: extract text, metadata, and analyze.

        Args:
            pdf_path: Path to the PDF file

        Returns:
            Dictionary with metadata, text, and analysis

        Raises:
            PDFExtractionError: If text extraction fails
            PDFMetadataError: If metadata extraction fails
            TextAnalysisError: If text analysis fails
        """
        text = self.extract_text(pdf_path)
        metadata = self.extract_metadata(pdf_path)
        analysis = self.analyze_text(text)

        return {
            "metadata": metadata.to_dict(),
            "text": text,
            "analysis": analysis.to_dict(),
        }

    def save_analysis(self, pdf_path: str, output_path: str) -> None:
        """
        Analyze PDF and save results to JSON file.

        Args:
            pdf_path: Path to the PDF file
            output_path: Path to output JSON file

        Raises:
            OSError: If file cannot be written
        """
        result = self.analyze_pdf(pdf_path)
        output = Path(output_path)
        output.parent.mkdir(parents=True, exist_ok=True)

        with open(output, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

        self.logger.info("Analysis saved to %s", output_path)

    def summarize(
        self,
        text: str,
        max_sentences: int = 5,
        language: Optional[str] = None,
    ) -> str:
        """
        Generate extractive summary of text.

        Args:
            text: Text to summarize
            max_sentences: Maximum sentences in summary
            language: Language code (auto-detected if None)

        Returns:
            Summary text
        """
        if not text or not text.strip():
            return ""

        if language is None:
            language = detect_language(text)

        return summarize_text(
            text,
            max_sentences=max_sentences,
            language=language,
        )


def main() -> None:
    """Command-line interface for PDF Analyzer."""
    import argparse
    import sys

    parser = argparse.ArgumentParser(
        description="PDF Analyzer - Extract and analyze PDF content",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("pdf_path", help="Path to PDF file")
    parser.add_argument(
        "-b", "--backend",
        default="pypdf",
        choices=["pypdf", "pdfplumber", "pymupdf"],
        help="Extraction backend",
    )
    parser.add_argument("-o", "--output", help="Output JSON file path")
    parser.add_argument("-s", "--summarize", action="store_true", help="Generate summary")
    parser.add_argument(
        "--max-sentences",
        type=int,
        default=5,
        help="Max sentences in summary",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose output")

    args = parser.parse_args()

    # Setup logging
    from shared.logging import setup_logging
    setup_logging(level=logging.DEBUG if args.verbose else logging.INFO)

    try:
        analyzer = PDFAnalyzer(backend=args.backend)
        print(f"Analyzing: {args.pdf_path}")
        result = analyzer.analyze_pdf(args.pdf_path)

        print("\n=== Metadata ===")
        for key, value in result["metadata"].items():
            print(f"  {key}: {value}")

        print("\n=== Analysis ===")
        for key, value in result["analysis"].items():
            if key != "word_frequency":
                print(f"  {key}: {value}")

        print(f"\n  Top Keywords: {', '.join(result['analysis']['top_keywords'])}")

        if args.summarize:
            summary = analyzer.summarize(result["text"], args.max_sentences)
            print(f"\n=== Summary ({args.max_sentences} sentences) ===")
            print(summary)

        if args.output:
            analyzer.save_analysis(args.pdf_path, args.output)
            print(f"\nResults saved to: {args.output}")

    except Exception as e:
        logger.exception("Analysis failed")
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    import logging
    import re
    main()
