"""
PDF Analyzer Module
Provides text extraction, analysis, and summarization capabilities for PDF files.
"""

import re
import json
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from datetime import datetime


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

    def __post_init__(self):
        if not self.extraction_date:
            self.extraction_date = datetime.now().isoformat()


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

    def __post_init__(self):
        if self.top_keywords is None:
            self.top_keywords = []
        if self.word_frequency is None:
            self.word_frequency = {}


class PDFAnalyzer:
    """
    Professional PDF text extraction and analysis tool.
    Supports multiple extraction backends and comprehensive text analysis.
    """

    def __init__(self, backend: str = "pypdf"):
        """
        Initialize PDF Analyzer.

        Args:
            backend: Extraction backend ('pypdf', 'pdfplumber', 'pymupdf')
        """
        self.backend = backend
        self._extractor = None
        self._initialize_backend()

    def _initialize_backend(self):
        """Initialize the selected extraction backend."""
        if self.backend == "pypdf":
            try:
                from pypdf import PdfReader
                self._extractor = "pypdf"
            except ImportError:
                raise ImportError("pypdf not installed. Run: pip install pypdf")
        elif self.backend == "pdfplumber":
            try:
                import pdfplumber
                self._extractor = "pdfplumber"
            except ImportError:
                raise ImportError("pdfplumber not installed. Run: pip install pdfplumber")
        elif self.backend == "pymupdf":
            try:
                import fitz
                self._extractor = "pymupdf"
            except ImportError:
                raise ImportError("pymupdf not installed. Run: pip install pymupdf")
        else:
            raise ValueError(f"Unknown backend: {self.backend}")

    def extract_text(self, pdf_path: str) -> str:
        """
        Extract text from a PDF file.

        Args:
            pdf_path: Path to the PDF file

        Returns:
            Extracted text as string
        """
        path = Path(pdf_path)
        if not path.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")

        if self._extractor == "pypdf":
            return self._extract_with_pypdf(path)
        elif self._extractor == "pdfplumber":
            return self._extract_with_pdfplumber(path)
        elif self._extractor == "pymupdf":
            return self._extract_with_pymupdf(path)

    def _extract_with_pypdf(self, path: Path) -> str:
        """Extract text using pypdf."""
        from pypdf import PdfReader
        reader = PdfReader(path)
        text_parts = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                text_parts.append(text)
        return "\n\n".join(text_parts)

    def _extract_with_pdfplumber(self, path: Path) -> str:
        """Extract text using pdfplumber."""
        import pdfplumber
        text_parts = []
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    text_parts.append(text)
        return "\n\n".join(text_parts)

    def _extract_with_pymupdf(self, path: Path) -> str:
        """Extract text using PyMuPDF."""
        import fitz
        text_parts = []
        doc = fitz.open(path)
        for page in doc:
            text = page.get_text()
            if text:
                text_parts.append(text)
        doc.close()
        return "\n\n".join(text_parts)

    def extract_metadata(self, pdf_path: str) -> PDFMetadata:
        """
        Extract metadata from a PDF file.

        Args:
            pdf_path: Path to the PDF file

        Returns:
            PDFMetadata object
        """
        path = Path(pdf_path)
        if not path.exists():
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")

        if self._extractor == "pypdf":
            return self._extract_metadata_pypdf(path)
        elif self._extractor == "pdfplumber":
            return self._extract_metadata_pdfplumber(path)
        elif self._extractor == "pymupdf":
            return self._extract_metadata_pymupdf(path)

    def _extract_metadata_pypdf(self, path: Path) -> PDFMetadata:
        """Extract metadata using pypdf."""
        from pypdf import PdfReader
        reader = PdfReader(path)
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
        with pdfplumber.open(path) as pdf:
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
        doc = fitz.open(path)
        meta = doc.metadata
        page_count = len(doc)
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
        """
        # Basic counts
        total_characters = len(text)
        words = re.findall(r'\b\w+\b', text.lower())
        total_words = len(words)

        # Sentence splitting (simple approach)
        sentences = re.split(r'[.!?]+', text)
        sentences = [s.strip() for s in sentences if s.strip()]
        total_sentences = len(sentences)

        # Paragraph splitting
        paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
        total_paragraphs = len(paragraphs)

        # Averages
        avg_words_per_sentence = total_words / total_sentences if total_sentences > 0 else 0
        avg_sentences_per_paragraph = total_sentences / total_paragraphs if total_paragraphs > 0 else 0

        # Word frequency
        stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
                      'of', 'with', 'by', 'from', 'as', 'is', 'was', 'are', 'were', 'been',
                      'be', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would',
                      'could', 'should', 'may', 'might', 'must', 'can', 'this', 'that',
                      'these', 'those', 'i', 'you', 'he', 'she', 'it', 'we', 'they',
                      'my', 'your', 'his', 'her', 'its', 'our', 'their', 'me', 'him',
                      'us', 'them', 'what', 'which', 'who', 'whom', 'whose', 'where',
                      'when', 'why', 'how', 'all', 'any', 'both', 'each', 'few', 'more',
                      'most', 'other', 'some', 'such', 'no', 'nor', 'not', 'only', 'own',
                      'same', 'so', 'than', 'too', 'very', 's', 't', 'just', 'now'}

        word_freq = {}
        for word in words:
            if word not in stop_words and len(word) > 2:
                word_freq[word] = word_freq.get(word, 0) + 1

        # Top keywords
        top_keywords = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)[:10]
        top_keywords = [kw[0] for kw in top_keywords]

        # Simple readability score (Flesch-Kincaid approximation)
        if total_sentences > 0 and total_words > 0:
            avg_sentence_length = total_words / total_sentences
            avg_syllables_per_word = sum(self._count_syllables(w) for w in words) / total_words
            readability_score = 206.835 - (1.015 * avg_sentence_length) - (84.6 * avg_syllables_per_word)
            readability_score = max(0, min(100, readability_score))
        else:
            readability_score = 0.0

        # Language detection (simple)
        language = self._detect_language(words)

        return TextAnalysis(
            total_characters=total_characters,
            total_words=total_words,
            total_sentences=total_sentences,
            total_paragraphs=total_paragraphs,
            avg_words_per_sentence=round(avg_words_per_sentence, 2),
            avg_sentences_per_paragraph=round(avg_sentences_per_paragraph, 2),
            language=language,
            readability_score=round(readability_score, 2),
            top_keywords=top_keywords,
            word_frequency=word_freq
        )

    def _count_syllables(self, word: str) -> int:
        """Count syllables in a word (approximation)."""
        word = word.lower()
        vowels = 'aeiouy'
        count = 0
        prev_was_vowel = False

        for char in word:
            is_vowel = char in vowels
            if is_vowel and not prev_was_vowel:
                count += 1
            prev_was_vowel = is_vowel

        # Adjust for silent e
        if word.endswith('e') and count > 1:
            count -= 1

        return max(1, count)

    def _detect_language(self, words: List[str]) -> str:
        """Simple language detection based on common words."""
        english_words = {'the', 'and', 'of', 'to', 'a', 'in', 'is', 'it', 'you', 'that',
                         'for', 'on', 'with', 'as', 'are', 'be', 'this', 'have', 'from'}
        persian_words = {'و', 'در', 'به', 'از', 'که', 'این', 'است', 'برای', 'با', 'آن',
                         'هم', 'یا', 'بر', 'شده', 'شدن', 'کردن', 'می', 'خواهد', 'بود'}

        english_count = sum(1 for w in words if w in english_words)
        persian_count = sum(1 for w in words if w in persian_words)

        if persian_count > english_count:
            return "persian"
        elif english_count > 0:
            return "english"
        return "unknown"

    def analyze_pdf(self, pdf_path: str) -> Dict[str, Any]:
        """
        Complete PDF analysis: extract text, metadata, and analyze.

        Args:
            pdf_path: Path to the PDF file

        Returns:
            Dictionary with metadata, text, and analysis
        """
        text = self.extract_text(pdf_path)
        metadata = self.extract_metadata(pdf_path)
        analysis = self.analyze_text(text)

        return {
            "metadata": asdict(metadata),
            "text": text,
            "analysis": asdict(analysis)
        }

    def save_analysis(self, pdf_path: str, output_path: str) -> None:
        """
        Analyze PDF and save results to JSON file.

        Args:
            pdf_path: Path to the PDF file
            output_path: Path to output JSON file
        """
        result = self.analyze_pdf(pdf_path)
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)

    def summarize(self, text: str, max_sentences: int = 5) -> str:
        """
        Simple extractive summarization based on sentence scoring.

        Args:
            text: Text to summarize
            max_sentences: Maximum sentences in summary

        Returns:
            Summary text
        """
        sentences = re.split(r'[.!?]+', text)
        sentences = [s.strip() for s in sentences if s.strip()]

        if len(sentences) <= max_sentences:
            return text

        # Score sentences by word frequency
        words = re.findall(r'\b\w+\b', text.lower())
        stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
                      'of', 'with', 'by', 'from', 'as', 'is', 'was', 'are', 'were', 'been',
                      'be', 'have', 'has', 'had', 'do', 'does', 'did', 'will', 'would',
                      'could', 'should', 'may', 'might', 'must', 'can'}

        word_freq = {}
        for word in words:
            if word not in stop_words and len(word) > 2:
                word_freq[word] = word_freq.get(word, 0) + 1

        sentence_scores = []
        for i, sentence in enumerate(sentences):
            sentence_words = re.findall(r'\b\w+\b', sentence.lower())
            score = sum(word_freq.get(w, 0) for w in sentence_words)
            sentence_scores.append((score, i, sentence))

        # Get top sentences
        sentence_scores.sort(reverse=True)
        top_sentences = sorted(sentence_scores[:max_sentences], key=lambda x: x[1])
        summary = '. '.join(s[2] for s in top_sentences) + '.'

        return summary


def main():
    """Command-line interface for PDF Analyzer."""
    import argparse

    parser = argparse.ArgumentParser(description="PDF Analyzer - Extract and analyze PDF content")
    parser.add_argument("pdf_path", help="Path to PDF file")
    parser.add_argument("-b", "--backend", default="pypdf",
                        choices=["pypdf", "pdfplumber", "pymupdf"],
                        help="Extraction backend")
    parser.add_argument("-o", "--output", help="Output JSON file path")
    parser.add_argument("-s", "--summarize", action="store_true",
                        help="Generate summary")
    parser.add_argument("--max-sentences", type=int, default=5,
                        help="Max sentences in summary")

    args = parser.parse_args()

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


if __name__ == "__main__":
    main()
