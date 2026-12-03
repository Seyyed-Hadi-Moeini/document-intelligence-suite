"""
Test suite for PDF Analyzer.
Comprehensive unit tests with pytest.
"""

import os
import tempfile
import json
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock

# Import the analyzer
from pdf_analyzer.analyzer import PDFAnalyzer, PDFMetadata, TextAnalysis

# Import shared text utilities
from shared.text import (
    clean_text,
    count_words,
    count_sentences,
    count_paragraphs,
    get_text_stats,
    extract_keywords,
    calculate_readability,
    detect_language,
    summarize_text,
    TextStats,
)

from shared.exceptions import ValidationError, PDFExtractionError


class TestPDFMetadata:
    """Tests for PDFMetadata dataclass."""

    def test_creation_with_required_fields(self) -> None:
        """Test creating metadata with required fields."""
        metadata = PDFMetadata(
            filename="test.pdf",
            file_size=1024,
            page_count=5,
        )
        assert metadata.filename == "test.pdf"
        assert metadata.file_size == 1024
        assert metadata.page_count == 5
        assert metadata.extraction_date != ""

    def test_creation_with_all_fields(self) -> None:
        """Test creating metadata with all fields."""
        metadata = PDFMetadata(
            filename="test.pdf",
            file_size=1024,
            page_count=5,
            author="Test Author",
            title="Test Title",
            subject="Test Subject",
        )
        assert metadata.author == "Test Author"
        assert metadata.title == "Test Title"
        assert metadata.subject == "Test Subject"

    def test_to_dict(self) -> None:
        """Test conversion to dictionary."""
        metadata = PDFMetadata(
            filename="test.pdf",
            file_size=1024,
            page_count=5,
            author="Test Author",
        )
        data = metadata.to_dict()
        assert isinstance(data, dict)
        assert data["filename"] == "test.pdf"
        assert data["author"] == "Test Author"


class TestTextAnalysis:
    """Tests for TextAnalysis dataclass."""

    def test_creation_with_required_fields(self) -> None:
        """Test creating analysis with required fields."""
        analysis = TextAnalysis(
            total_characters=100,
            total_words=20,
            total_sentences=2,
            total_paragraphs=1,
            avg_words_per_sentence=10.0,
            avg_sentences_per_paragraph=2.0,
        )
        assert analysis.total_words == 20
        assert analysis.top_keywords == []
        assert analysis.word_frequency == {}

    def test_creation_with_all_fields(self) -> None:
        """Test creating analysis with all fields."""
        analysis = TextAnalysis(
            total_characters=1000,
            total_words=200,
            total_sentences=10,
            total_paragraphs=3,
            avg_words_per_sentence=20.0,
            avg_sentences_per_paragraph=3.33,
            language="en",
            readability_score=65.5,
            top_keywords=["test", "analysis", "pdf"],
            word_frequency={"test": 5, "analysis": 3, "pdf": 2},
        )
        assert analysis.language == "en"
        assert analysis.readability_score == 65.5
        assert len(analysis.top_keywords) == 3

    def test_to_dict(self) -> None:
        """Test conversion to dictionary."""
        analysis = TextAnalysis(
            total_characters=100,
            total_words=20,
            total_sentences=2,
            total_paragraphs=1,
            avg_words_per_sentence=10.0,
            avg_sentences_per_paragraph=2.0,
            top_keywords=["test"],
            word_frequency={"test": 2},
        )
        data = analysis.to_dict()
        assert isinstance(data, dict)
        assert data["top_keywords"] == ["test"]


class TestPDFAnalyzer:
    """Tests for PDFAnalyzer class."""

    @pytest.fixture
    def analyzer(self) -> PDFAnalyzer:
        """Create a PDFAnalyzer instance with pypdf backend."""
        return PDFAnalyzer(backend="pypdf")

    def test_initialization_valid_backend(self) -> None:
        """Test initialization with valid backend."""
        analyzer = PDFAnalyzer(backend="pypdf")
        assert analyzer.backend == "pypdf"

    def test_initialization_invalid_backend(self) -> None:
        """Test initialization with invalid backend."""
        with pytest.raises(ValidationError) as exc_info:
            PDFAnalyzer(backend="invalid")
        assert "Unsupported backend" in str(exc_info.value)

    def test_initialization_case_insensitive(self) -> None:
        """Test backend name is case insensitive."""
        analyzer = PDFAnalyzer(backend="PyPDF")
        assert analyzer.backend == "pypdf"

    @pytest.fixture
    def sample_text(self) -> str:
        """Sample text for testing."""
        return (
            "This is a test document for the PDF Analyzer. "
            "It contains multiple sentences to analyze. "
            "The analyzer should count words, sentences, and paragraphs. "
            "It should also extract keywords and calculate readability scores. "
            "This is the final sentence in this test paragraph."
        )

    def test_analyze_text_basic(self, analyzer: PDFAnalyzer, sample_text: str) -> None:
        """Test basic text analysis."""
        analysis = analyzer.analyze_text(sample_text)

        assert analysis.total_characters > 0
        assert analysis.total_words > 0
        assert analysis.total_sentences == 5
        assert analysis.total_paragraphs == 1
        assert analysis.avg_words_per_sentence > 0
        assert len(analysis.top_keywords) > 0
        assert analysis.readability_score >= 0
        assert analysis.language in ["en", "unknown"]

    def test_analyze_text_empty(self, analyzer: PDFAnalyzer) -> None:
        """Test analysis of empty text."""
        analysis = analyzer.analyze_text("")
        assert analysis.total_characters == 0
        assert analysis.total_words == 0
        assert analysis.total_sentences == 0
        assert analysis.total_paragraphs == 0

    def test_analyze_text_whitespace_only(self, analyzer: PDFAnalyzer) -> None:
        """Test analysis of whitespace-only text."""
        analysis = analyzer.analyze_text("   \n\n  \t  ")
        assert analysis.total_words == 0

    def test_summarize_basic(self, analyzer: PDFAnalyzer, sample_text: str) -> None:
        """Test text summarization."""
        summary = analyzer.summarize(sample_text, max_sentences=3)
        assert len(summary) > 0
        assert summary.count(".") >= 2  # At least 2-3 sentences

    def test_summarize_short_text(self, analyzer: PDFAnalyzer) -> None:
        """Test summarization of text shorter than max_sentences."""
        text = "One sentence. Two sentence."
        summary = analyzer.summarize(text, max_sentences=5)
        assert summary == text

    def test_summarize_empty(self, analyzer: PDFAnalyzer) -> None:
        """Test summarization of empty text."""
        assert analyzer.summarize("") == ""
        assert analyzer.summarize("   ") == ""

    def test_detect_language_english(self, analyzer: PDFAnalyzer) -> None:
        """Test English language detection."""
        text = "This is a test document with common English words."
        analysis = analyzer.analyze_text(text)
        assert analysis.language == "en"

    def test_detect_language_persian(self, analyzer: PDFAnalyzer) -> None:
        """Test Persian language detection."""
        text = "این یک متن تستی به زبان فارسی است برای بررسی تشخیص زبان."
        analysis = analyzer.analyze_text(text)
        assert analysis.language == "fa"


class TestPDFAnalyzerWithMock:
    """Tests for PDFAnalyzer with mocked backends."""

    @pytest.fixture
    def analyzer(self) -> PDFAnalyzer:
        """Create a PDFAnalyzer instance with pypdf backend."""
        return PDFAnalyzer(backend="pypdf")

    @pytest.fixture
    def mock_pdf_path(self) -> str:
        """Mock PDF path."""
        return "/fake/path/test.pdf"

    def test_extract_text_file_not_found(self, analyzer: PDFAnalyzer) -> None:
        """Test extraction with non-existent file."""
        with pytest.raises(FileNotFoundError):
            analyzer.extract_text("/non/existent/file.pdf")

    def test_extract_metadata_file_not_found(self, analyzer: PDFAnalyzer) -> None:
        """Test metadata extraction with non-existent file."""
        with pytest.raises(FileNotFoundError):
            analyzer.extract_metadata("/non/existent/file.pdf")

    @patch("pypdf.PdfReader")
    def test_extract_with_pypdf_success(
        self,
        mock_reader_class: MagicMock,
        analyzer: PDFAnalyzer,
        mock_pdf_path: str,
    ) -> None:
        """Test successful text extraction with pypdf."""
        mock_reader = MagicMock()
        mock_page1 = MagicMock()
        mock_page1.extract_text.return_value = "Page 1 text"
        mock_page2 = MagicMock()
        mock_page2.extract_text.return_value = "Page 2 text"
        mock_reader.pages = [mock_page1, mock_page2]
        mock_reader_class.return_value = mock_reader

        with patch("pathlib.Path.exists", return_value=True):
            with patch("pathlib.Path.is_file", return_value=True):
                text = analyzer._extract_with_pypdf(Path(mock_pdf_path))

        assert "Page 1 text" in text
        assert "Page 2 text" in text

    @patch("pypdf.PdfReader")
    def test_extract_metadata_pypdf(
        self,
        mock_reader_class: MagicMock,
        analyzer: PDFAnalyzer,
        mock_pdf_path: str,
    ) -> None:
        """Test metadata extraction with pypdf."""
        mock_reader = MagicMock()
        mock_reader.pages = [MagicMock(), MagicMock()]
        mock_reader.metadata = {
            "/Author": "Test Author",
            "/Title": "Test Title",
            "/Subject": "Test Subject",
            "/Creator": "Test Creator",
            "/Producer": "Test Producer",
            "/CreationDate": "D:20240101000000",
            "/ModDate": "D:20240102000000",
        }
        mock_reader_class.return_value = mock_reader

        with patch("pathlib.Path.exists", return_value=True):
            with patch("pathlib.Path.stat") as mock_stat:
                mock_stat.return_value.st_size = 1024
                metadata = analyzer._extract_metadata_pypdf(Path(mock_pdf_path))

        assert metadata.filename == "test.pdf"
        assert metadata.page_count == 2
        assert metadata.author == "Test Author"
        assert metadata.title == "Test Title"

    def test_extract_with_pdfplumber(
        self,
        analyzer: PDFAnalyzer,
        mock_pdf_path: str,
    ) -> None:
        """Test text extraction with pdfplumber."""
        pytest.importorskip("pdfplumber")
        
        with patch("pdfplumber.open") as mock_open:
            mock_pdf = MagicMock()
            mock_page1 = MagicMock()
            mock_page1.extract_text.return_value = "Page 1 text"
            mock_page2 = MagicMock()
            mock_page2.extract_text.return_value = "Page 2 text"
            mock_pdf.pages = [mock_page1, mock_page2]
            mock_open.return_value.__enter__.return_value = mock_pdf

            analyzer_pdfplumber = PDFAnalyzer(backend="pdfplumber")

            with patch("pathlib.Path.exists", return_value=True):
                with patch("pathlib.Path.is_file", return_value=True):
                    text = analyzer_pdfplumber._extract_with_pdfplumber(Path(mock_pdf_path))

            assert "Page 1 text" in text
            assert "Page 2 text" in text

    def test_extract_with_pymupdf(
        self,
        analyzer: PDFAnalyzer,
        mock_pdf_path: str,
    ) -> None:
        """Test text extraction with pymupdf."""
        pytest.importorskip("fitz")
        
        with patch("fitz.open") as mock_fitz_open:
            mock_doc = MagicMock()
            mock_page1 = MagicMock()
            mock_page1.get_text.return_value = "Page 1 text"
            mock_page2 = MagicMock()
            mock_page2.get_text.return_value = "Page 2 text"
            mock_doc.__iter__.return_value = [mock_page1, mock_page2]
            mock_doc.__len__.return_value = 2
            mock_fitz_open.return_value = mock_doc

            analyzer_pymupdf = PDFAnalyzer(backend="pymupdf")

            with patch("pathlib.Path.exists", return_value=True):
                with patch("pathlib.Path.is_file", return_value=True):
                    text = analyzer_pymupdf._extract_with_pymupdf(Path(mock_pdf_path))

            assert "Page 1 text" in text
            assert "Page 2 text" in text


class TestIntegration:
    """Integration tests (require actual PDF files)."""

    @pytest.fixture
    def analyzer(self) -> PDFAnalyzer:
        """Create a PDFAnalyzer instance with pypdf backend."""
        return PDFAnalyzer(backend="pypdf")

    @pytest.fixture
    def test_pdf_path(self) -> str:
        """Create a test PDF using reportlab if available."""
        try:
            from reportlab.lib.pagesizes import letter
            from reportlab.pdfgen import canvas

            temp_dir = tempfile.gettempdir()
            pdf_path = os.path.join(temp_dir, "test_analyzer_document.pdf")

            c = canvas.Canvas(pdf_path, pagesize=letter)
            width, height = letter

            c.setAuthor("Test Author")
            c.setTitle("Test Document")
            c.setSubject("Testing PDF Analyzer")
            c.setCreator("PDF Analyzer Test Suite")

            # Page 1
            c.drawString(100, height - 100, "Test Document for PDF Analyzer")
            c.drawString(100, height - 130, "This is a sample PDF document used for testing.")
            c.drawString(100, height - 160, "It contains multiple sentences. This is the second sentence.")
            c.drawString(100, height - 190, "And this is the third sentence with more words to analyze.")
            c.drawString(100, height - 220, "The analyzer should extract text, metadata, and perform analysis.")

            # Page 2
            c.showPage()
            c.drawString(100, height - 100, "Second Page Content")
            c.drawString(100, height - 130, "Another page with different content.")
            c.drawString(100, height - 160, "Keywords like analysis, extraction, and testing appear here.")
            c.drawString(100, height - 190, "The word frequency should capture these important terms.")

            c.save()
            yield pdf_path

            # Cleanup
            if os.path.exists(pdf_path):
                os.unlink(pdf_path)

        except ImportError:
            pytest.skip("reportlab not available, skipping PDF creation test")

    def test_full_analysis_with_real_pdf(
        self,
        analyzer: PDFAnalyzer,
        test_pdf_path: str,
    ) -> None:
        """Test complete PDF analysis with real PDF."""
        result = analyzer.analyze_pdf(test_pdf_path)

        assert "metadata" in result
        assert "text" in result
        assert "analysis" in result

        assert result["metadata"]["page_count"] == 2
        assert result["analysis"]["total_words"] > 0
        assert len(result["analysis"]["top_keywords"]) > 0

    def test_save_analysis(self, analyzer: PDFAnalyzer, test_pdf_path: str) -> None:
        """Test saving analysis to JSON file."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            output_path = f.name

        try:
            analyzer.save_analysis(test_pdf_path, output_path)

            with open(output_path, "r", encoding="utf-8") as f:
                saved_data = json.load(f)

            assert "metadata" in saved_data
            assert "text" in saved_data
            assert "analysis" in saved_data

        finally:
            if os.path.exists(output_path):
                os.unlink(output_path)


class TestSharedTextUtilities:
    """Tests for shared text processing utilities."""

    def test_clean_text(self) -> None:
        """Test text cleaning."""
        assert clean_text("  hello   world  ") == "hello world"
        # clean_text replaces all whitespace (including newlines) with single space
        assert clean_text("hello\n\nworld") == "hello world"
        assert clean_text("") == ""

    def test_count_words_english(self) -> None:
        """Test word counting for English."""
        assert count_words("Hello world") == 2
        assert count_words("This is a test") == 4
        assert count_words("") == 0

    def test_count_sentences(self) -> None:
        """Test sentence counting."""
        assert count_sentences("Hello. World!") == 2
        assert count_sentences("One. Two. Three.") == 3
        assert count_sentences("No punctuation") == 1
        assert count_sentences("") == 0

    def test_count_paragraphs(self) -> None:
        """Test paragraph counting."""
        assert count_paragraphs("Para 1\n\nPara 2") == 2
        assert count_paragraphs("Single paragraph") == 1
        assert count_paragraphs("") == 0

    def test_get_text_stats(self) -> None:
        """Test comprehensive text statistics."""
        text = "This is a test. It has two sentences."
        stats = get_text_stats(text)

        assert isinstance(stats, TextStats)
        assert stats.character_count > 0
        assert stats.word_count == 8
        assert stats.sentence_count == 2
        assert stats.paragraph_count == 1

    def test_extract_keywords(self) -> None:
        """Test keyword extraction."""
        text = "The PDF analyzer analyzes PDF documents. Analysis is important."
        keywords = extract_keywords(text, top_n=5)

        assert "pdf" in keywords
        assert "analyzer" in keywords
        assert "analysis" in keywords
        assert "the" not in keywords  # Stop word filtered

    def test_calculate_readability(self) -> None:
        """Test readability calculation."""
        text = "This is a simple sentence. This is another simple sentence."
        score = calculate_readability(text)

        assert isinstance(score, float)
        assert 0 <= score <= 100

    def test_detect_language(self) -> None:
        """Test language detection."""
        # Need more than 2 English stop words to trigger detection
        assert detect_language("This is a test document with common English words") == "en"
        assert detect_language("این متن فارسی است") == "fa"
        assert detect_language("") == "unknown"

    def test_summarize_text(self) -> None:
        """Test text summarization."""
        text = (
            "The PDF Analyzer is a powerful tool for extracting text. "
            "It supports multiple backends. "
            "Users can choose their preferred backend. "
            "The tool is designed to be flexible. "
            "It provides comprehensive analysis features."
        )
        summary = summarize_text(text, max_sentences=2)

        assert len(summary) > 0
        assert summary.count(".") == 2


# Allow running tests directly
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
