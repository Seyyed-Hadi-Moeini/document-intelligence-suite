"""
Shared Utilities Module
Common utilities, exceptions, logging, and configuration for AI_pro.
"""

from shared.exceptions import (
    AIProError,
    PDFExtractionError,
    PDFMetadataError,
    TextAnalysisError,
    TaskSchedulerError,
    TaskExecutionError,
    WorkflowGenerationError,
    SystemCommandError,
    ConfigurationError,
    ValidationError,
)
from shared.logging import setup_logging, get_logger
from shared.config import Settings, get_settings
from shared.text import (
    clean_text,
    count_words,
    count_sentences,
    count_paragraphs,
    extract_keywords,
    calculate_readability,
    detect_language,
    summarize_text,
    STOP_WORDS_EN,
    STOP_WORDS_FA,
)

__all__ = [
    # Exceptions
    "AIProError",
    "PDFExtractionError",
    "PDFMetadataError",
    "TextAnalysisError",
    "TaskSchedulerError",
    "TaskExecutionError",
    "WorkflowGenerationError",
    "SystemCommandError",
    "ConfigurationError",
    "ValidationError",
    # Logging
    "setup_logging",
    "get_logger",
    # Config
    "Settings",
    "get_settings",
    # Text processing
    "clean_text",
    "count_words",
    "count_sentences",
    "count_paragraphs",
    "extract_keywords",
    "calculate_readability",
    "detect_language",
    "summarize_text",
    "STOP_WORDS_EN",
    "STOP_WORDS_FA",
]

__version__ = "1.0.0"
