"""
Text Processing Module
Shared text processing utilities for PDF analysis and other modules.
"""

import re
from typing import List, Dict, Optional, Set
from dataclasses import dataclass


# Common stop words for English
STOP_WORDS_EN: Set[str] = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "as", "is", "was", "are", "were", "been",
    "be", "have", "has", "had", "do", "does", "did", "will", "would",
    "could", "should", "may", "might", "must", "can", "this", "that",
    "these", "those", "i", "you", "he", "she", "it", "we", "they",
    "my", "your", "his", "her", "its", "our", "their", "me", "him",
    "us", "them", "what", "which", "who", "whom", "whose", "where",
    "when", "why", "how", "all", "any", "both", "each", "few", "more",
    "most", "other", "some", "such", "no", "nor", "not", "only", "own",
    "same", "so", "than", "too", "very", "s", "t", "just", "now",
    "then", "here", "there", "when", "where", "why", "how", "if",
    "because", "while", "until", "unless", "since", "once", "than",
    "again", "further", "also", "even", "still", "already", "yet",
}

# Common stop words for Persian/Farsi
STOP_WORDS_FA: Set[str] = {
    "و", "در", "به", "از", "که", "این", "است", "برای", "با", "آن",
    "هم", "یا", "بر", "شده", "شدن", "کردن", "می", "خواهد", "بود",
    "به", "تا", "را", "هر", "یک", "دو", "سه", "چهار", "پنج", "شش",
    "هفت", "هشت", "نه", "ده", "کم", "زیاد", "بیشتر", "کمتر", "مثل",
    "مانند", "مشابه", "درباره", "قرب", "نزدیک", "داخل", "خارج",
    "بالا", "پایین", "چپ", "راست", "قبل", "بعد", "اول", "آخر",
    "جدید", "قدیمی", "بزرگ", "کوچک", "خوب", "بد", "سریع", "کند",
}


@dataclass
class TextStats:
    """Statistics for analyzed text."""
    character_count: int
    word_count: int
    sentence_count: int
    paragraph_count: int
    avg_words_per_sentence: float
    avg_sentences_per_paragraph: float


def clean_text(text: str) -> str:
    """
    Clean and normalize text.

    Args:
        text: Raw text input

    Returns:
        Cleaned text
    """
    if not text:
        return ""

    # Replace multiple whitespace with single space
    text = re.sub(r"\s+", " ", text)
    # Remove zero-width characters
    text = re.sub(r"[\u200b-\u200f\ufeff]", "", text)
    # Normalize line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text.strip()


def count_words(text: str, language: str = "en") -> int:
    """
    Count words in text.

    Args:
        text: Input text
        language: Language code ('en' or 'fa')

    Returns:
        Word count
    """
    if not text:
        return 0

    if language == "fa":
        # Persian words are separated by spaces or zero-width non-joiner
        words = re.findall(r"[\u0600-\u06FF\u0750-\u077F]+", text)
    else:
        # English words
        words = re.findall(r"\b\w+\b", text.lower())

    return len(words)


def count_sentences(text: str) -> int:
    """
    Count sentences in text.

    Args:
        text: Input text

    Returns:
        Sentence count
    """
    if not text:
        return 0

    # Split on sentence-ending punctuation followed by space or end
    sentences = re.split(r"[.!?]+(?:\s+|$)", text)
    return len([s for s in sentences if s.strip()])


def count_paragraphs(text: str) -> int:
    """
    Count paragraphs in text.

    Args:
        text: Input text

    Returns:
        Paragraph count
    """
    if not text:
        return 0

    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    return len(paragraphs)


def get_text_stats(text: str, language: str = "en") -> TextStats:
    """
    Get comprehensive text statistics.

    Args:
        text: Input text
        language: Language code

    Returns:
        TextStats object
    """
    char_count = len(text)
    word_count = count_words(text, language)
    sentence_count = count_sentences(text)
    paragraph_count = count_paragraphs(text)

    avg_words_per_sentence = (
        word_count / sentence_count if sentence_count > 0 else 0.0
    )
    avg_sentences_per_paragraph = (
        sentence_count / paragraph_count if paragraph_count > 0 else 0.0
    )

    return TextStats(
        character_count=char_count,
        word_count=word_count,
        sentence_count=sentence_count,
        paragraph_count=paragraph_count,
        avg_words_per_sentence=round(avg_words_per_sentence, 2),
        avg_sentences_per_paragraph=round(avg_sentences_per_paragraph, 2),
    )


def extract_keywords(
    text: str,
    top_n: int = 10,
    language: str = "en",
    min_word_length: int = 3,
    stop_words: Optional[Set[str]] = None,
) -> List[str]:
    """
    Extract top keywords from text using frequency analysis.

    Args:
        text: Input text
        top_n: Number of top keywords to return
        language: Language code
        min_word_length: Minimum word length to consider
        stop_words: Custom stop words set

    Returns:
        List of top keywords
    """
    if not text:
        return []

    # Select stop words
    if stop_words is None:
        if language == "fa":
            stop_words = STOP_WORDS_FA
        else:
            stop_words = STOP_WORDS_EN

    # Extract words
    if language == "fa":
        words = re.findall(r"[\u0600-\u06FF\u0750-\u077F]+", text)
    else:
        words = re.findall(r"\b\w+\b", text.lower())

    # Count frequencies
    freq: Dict[str, int] = {}
    for word in words:
        if len(word) >= min_word_length and word not in stop_words:
            freq[word] = freq.get(word, 0) + 1

    # Sort by frequency
    sorted_words = sorted(freq.items(), key=lambda x: x[1], reverse=True)
    return [word for word, _ in sorted_words[:top_n]]


def _count_syllables(word: str) -> int:
    """
    Count syllables in an English word (approximation).

    Args:
        word: Input word

    Returns:
        Syllable count
    """
    word = word.lower()
    vowels = "aeiouy"
    count = 0
    prev_was_vowel = False

    for char in word:
        is_vowel = char in vowels
        if is_vowel and not prev_was_vowel:
            count += 1
        prev_was_vowel = is_vowel

    # Adjust for silent e
    if word.endswith("e") and count > 1:
        count -= 1

    return max(1, count)


def calculate_readability(text: str, language: str = "en") -> float:
    """
    Calculate Flesch-Kincaid readability score.

    Args:
        text: Input text
        language: Language code

    Returns:
        Readability score (0-100, higher is more readable)
    """
    if not text or language != "en":
        return 0.0

    stats = get_text_stats(text, language)
    if stats.sentence_count == 0 or stats.word_count == 0:
        return 0.0

    # Extract words for syllable counting
    words = re.findall(r"\b\w+\b", text.lower())
    total_syllables = sum(_count_syllables(w) for w in words)
    avg_syllables_per_word = total_syllables / stats.word_count

    # Flesch Reading Ease formula
    score = (
        206.835
        - (1.015 * stats.avg_words_per_sentence)
        - (84.6 * avg_syllables_per_word)
    )

    return round(max(0.0, min(100.0, score)), 2)


def detect_language(text: str) -> str:
    """
    Simple language detection based on character sets and common words.

    Args:
        text: Input text

    Returns:
        Language code ('en', 'fa', or 'unknown')
    """
    if not text:
        return "unknown"

    # Check for Persian characters
    persian_chars = len(re.findall(r"[\u0600-\u06FF\u0750-\u077F]", text))
    total_chars = len(re.findall(r"[\w\u0600-\u06FF\u0750-\u077F]", text))

    if total_chars == 0:
        return "unknown"

    persian_ratio = persian_chars / total_chars

    if persian_ratio > 0.3:
        return "fa"

    # Check for common English words
    words = set(re.findall(r"\b\w+\b", text.lower()))
    english_indicators = words & STOP_WORDS_EN

    if len(english_indicators) > 2:
        return "en"

    return "unknown"


def summarize_text(
    text: str,
    max_sentences: int = 5,
    language: str = "en",
    min_sentence_length: int = 10,
) -> str:
    """
    Generate extractive summary by scoring sentences.

    Args:
        text: Input text
        max_sentences: Maximum sentences in summary
        language: Language code
        min_sentence_length: Minimum sentence length to consider

    Returns:
        Summary text
    """
    if not text:
        return ""

    # Split into sentences
    sentences = re.split(r"[.!?]+(?:\s+|$)", text)
    sentences = [s.strip() for s in sentences if s.strip() and len(s.strip()) >= min_sentence_length]

    if len(sentences) <= max_sentences:
        return ". ".join(sentences) + "."

    # Score sentences by keyword frequency
    keywords = extract_keywords(text, top_n=50, language=language)
    keyword_set = set(keywords)

    sentence_scores = []
    for i, sentence in enumerate(sentences):
        words = re.findall(r"\b\w+\b", sentence.lower())
        score = sum(1 for w in words if w in keyword_set)
        # Boost score for earlier sentences (lead bias)
        position_bonus = 1.0 / (i + 1)
        sentence_scores.append((score + position_bonus, i, sentence))

    # Get top sentences
    sentence_scores.sort(reverse=True)
    top_sentences = sorted(sentence_scores[:max_sentences], key=lambda x: x[1])

    return ". ".join(s[2] for s in top_sentences) + "."
