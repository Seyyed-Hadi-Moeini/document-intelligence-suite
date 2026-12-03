"""
Test suite for PDF Analyzer.
"""

import os
import tempfile
import json
from pathlib import Path

# Try to import the analyzer
try:
    from analyzer import PDFAnalyzer, PDFMetadata, TextAnalysis
except ImportError:
    import sys
    sys.path.insert(0, str(Path(__file__).parent))
    from analyzer import PDFAnalyzer, PDFMetadata, TextAnalysis


def create_test_pdf():
    """Create a simple test PDF using reportlab if available."""
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas

        # Create a temporary PDF file
        temp_dir = tempfile.gettempdir()
        pdf_path = os.path.join(temp_dir, "test_document.pdf")

        c = canvas.Canvas(pdf_path, pagesize=letter)
        width, height = letter

        # Add metadata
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
        return pdf_path
    except ImportError:
        print("reportlab not available, skipping PDF creation test")
        return None


def test_text_analysis():
    """Test the text analysis functionality."""
    print("Testing Text Analysis...")

    analyzer = PDFAnalyzer(backend="pypdf")

    test_text = """
    This is a test document for the PDF Analyzer.
    It contains multiple sentences to analyze.
    The analyzer should count words, sentences, and paragraphs.
    It should also extract keywords and calculate readability scores.
    This is the final sentence in this test paragraph.
    """

    analysis = analyzer.analyze_text(test_text)

    assert analysis.total_characters > 0
    assert analysis.total_words > 0
    assert analysis.total_sentences == 5
    assert analysis.total_paragraphs == 1
    assert analysis.avg_words_per_sentence > 0
    assert len(analysis.top_keywords) > 0
    assert analysis.readability_score >= 0
    assert analysis.language in ["english", "unknown"]

    print(f"  Characters: {analysis.total_characters}")
    print(f"  Words: {analysis.total_words}")
    print(f"  Sentences: {analysis.total_sentences}")
    print(f"  Paragraphs: {analysis.total_paragraphs}")
    print(f"  Avg words/sentence: {analysis.avg_words_per_sentence}")
    print(f"  Top keywords: {analysis.top_keywords}")
    print(f"  Readability: {analysis.readability_score}")
    print(f"  Language: {analysis.language}")

    print("  ✓ Text analysis test passed")
    return True


def test_pdf_extraction(pdf_path: str):
    """Test PDF text extraction."""
    print("Testing PDF Extraction...")

    analyzer = PDFAnalyzer(backend="pypdf")

    text = analyzer.extract_text(pdf_path)
    assert text is not None
    assert len(text) > 0
    assert "Test Document" in text
    assert "PDF Analyzer" in text

    print(f"  Extracted {len(text)} characters")
    print(f"  First 200 chars: {text[:200]}...")
    print("  ✓ PDF extraction test passed")
    return True


def test_metadata_extraction(pdf_path: str):
    """Test PDF metadata extraction."""
    print("Testing Metadata Extraction...")

    analyzer = PDFAnalyzer(backend="pypdf")

    metadata = analyzer.extract_metadata(pdf_path)

    assert metadata.filename == "test_document.pdf"
    assert metadata.page_count == 2
    assert metadata.author == "Test Author"
    assert metadata.title == "Test Document"
    assert metadata.subject == "Testing PDF Analyzer"

    print(f"  Filename: {metadata.filename}")
    print(f"  Pages: {metadata.page_count}")
    print(f"  Author: {metadata.author}")
    print(f"  Title: {metadata.title}")
    print(f"  Subject: {metadata.subject}")
    print("  ✓ Metadata extraction test passed")
    return True


def test_full_analysis(pdf_path: str):
    """Test complete PDF analysis."""
    print("Testing Full PDF Analysis...")

    analyzer = PDFAnalyzer(backend="pypdf")

    result = analyzer.analyze_pdf(pdf_path)

    assert "metadata" in result
    assert "text" in result
    assert "analysis" in result

    assert result["metadata"]["page_count"] == 2
    assert result["analysis"]["total_words"] > 0
    assert len(result["analysis"]["top_keywords"]) > 0

    print(f"  Metadata keys: {list(result['metadata'].keys())}")
    print(f"  Analysis keys: {list(result['analysis'].keys())}")
    print(f"  Text length: {len(result['text'])}")
    print("  ✓ Full analysis test passed")
    return True


def test_save_analysis(pdf_path: str):
    """Test saving analysis to JSON."""
    print("Testing Save Analysis...")

    analyzer = PDFAnalyzer(backend="pypdf")

    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        output_path = f.name

    try:
        analyzer.save_analysis(pdf_path, output_path)

        with open(output_path, 'r', encoding='utf-8') as f:
            saved_data = json.load(f)

        assert "metadata" in saved_data
        assert "text" in saved_data
        assert "analysis" in saved_data

        print(f"  Saved to: {output_path}")
        print(f"  File size: {os.path.getsize(output_path)} bytes")
        print("  ✓ Save analysis test passed")
        return True
    finally:
        if os.path.exists(output_path):
            os.unlink(output_path)


def test_summarization():
    """Test text summarization."""
    print("Testing Summarization...")

    analyzer = PDFAnalyzer(backend="pypdf")

    long_text = """
    The PDF Analyzer is a powerful tool for extracting and analyzing text from PDF documents.
    It supports multiple extraction backends including pypdf, pdfplumber, and PyMuPDF.
    The analyzer can extract metadata such as author, title, and creation date.
    It performs comprehensive text analysis including word count, sentence count, and readability scores.
    Keyword extraction helps identify the most important terms in the document.
    The summarization feature creates concise summaries by scoring sentences.
    This makes it easy to quickly understand the content of large PDF files.
    Users can choose their preferred backend based on their specific needs.
    The tool is designed to be flexible and extensible for various use cases.
    """

    summary = analyzer.summarize(long_text, max_sentences=3)

    assert len(summary) > 0
    assert summary.count('.') >= 2  # At least 2-3 sentences

    print(f"  Original length: {len(long_text)}")
    print(f"  Summary length: {len(summary)}")
    print(f"  Summary: {summary}")
    print("  ✓ Summarization test passed")
    return True


def test_dataclasses():
    """Test dataclass serialization."""
    print("Testing Dataclasses...")

    from dataclasses import asdict

    metadata = PDFMetadata(
        filename="test.pdf",
        file_size=1024,
        page_count=5,
        author="Test Author",
        title="Test Title"
    )

    metadata_dict = asdict(metadata)
    assert metadata_dict["filename"] == "test.pdf"
    assert metadata_dict["page_count"] == 5

    analysis = TextAnalysis(
        total_characters=1000,
        total_words=200,
        total_sentences=10,
        total_paragraphs=3,
        avg_words_per_sentence=20.0,
        avg_sentences_per_paragraph=3.33,
        language="english",
        readability_score=65.5,
        top_keywords=["test", "analysis", "pdf"],
        word_frequency={"test": 5, "analysis": 3, "pdf": 2}
    )

    analysis_dict = asdict(analysis)
    assert analysis_dict["total_words"] == 200
    assert len(analysis_dict["top_keywords"]) == 3

    print("  ✓ Dataclass test passed")
    return True


def run_all_tests():
    """Run all tests."""
    print("=" * 60)
    print("PDF Analyzer Test Suite")
    print("=" * 60)

    # Test dataclasses first (no PDF needed)
    test_dataclasses()
    test_text_analysis()
    test_summarization()

    # Create test PDF for extraction tests
    pdf_path = create_test_pdf()

    if pdf_path and os.path.exists(pdf_path):
        test_pdf_extraction(pdf_path)
        test_metadata_extraction(pdf_path)
        test_full_analysis(pdf_path)
        test_save_analysis(pdf_path)

        # Cleanup
        os.unlink(pdf_path)
        print("\n  Test PDF cleaned up")
    else:
        print("\n  Skipping PDF extraction tests (reportlab not available)")

    print("\n" + "=" * 60)
    print("All tests passed! ✓")
    print("=" * 60)


if __name__ == "__main__":
    run_all_tests()
