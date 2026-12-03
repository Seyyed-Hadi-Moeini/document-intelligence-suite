"""
Custom Exceptions Module
Defines all custom exceptions for the AI_pro project.
"""

from typing import Optional, Any, Dict


class AIProError(Exception):
    """Base exception for all AI_pro errors."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "INTERNAL_ERROR",
        details: Optional[Dict[str, Any]] = None,
        cause: Optional[Exception] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.details = details or {}
        self.cause = cause

    def __str__(self) -> str:
        return f"[{self.code}] {self.message}"


class PDFExtractionError(AIProError):
    """Raised when PDF text extraction fails."""

    def __init__(
        self,
        message: str,
        *,
        file_path: Optional[str] = None,
        backend: Optional[str] = None,
        cause: Optional[Exception] = None,
    ) -> None:
        details = {}
        if file_path:
            details["file_path"] = file_path
        if backend:
            details["backend"] = backend
        super().__init__(
            message,
            code="PDF_EXTRACTION_ERROR",
            details=details,
            cause=cause,
        )


class PDFMetadataError(AIProError):
    """Raised when PDF metadata extraction fails."""

    def __init__(
        self,
        message: str,
        *,
        file_path: Optional[str] = None,
        backend: Optional[str] = None,
        cause: Optional[Exception] = None,
    ) -> None:
        details = {}
        if file_path:
            details["file_path"] = file_path
        if backend:
            details["backend"] = backend
        super().__init__(
            message,
            code="PDF_METADATA_ERROR",
            details=details,
            cause=cause,
        )


class TextAnalysisError(AIProError):
    """Raised when text analysis fails."""

    def __init__(
        self,
        message: str,
        *,
        text_length: Optional[int] = None,
        cause: Optional[Exception] = None,
    ) -> None:
        details = {}
        if text_length is not None:
            details["text_length"] = text_length
        super().__init__(
            message,
            code="TEXT_ANALYSIS_ERROR",
            details=details,
            cause=cause,
        )


class TaskSchedulerError(AIProError):
    """Raised when task scheduler operations fail."""

    def __init__(
        self,
        message: str,
        *,
        task_id: Optional[str] = None,
        cause: Optional[Exception] = None,
    ) -> None:
        details = {}
        if task_id:
            details["task_id"] = task_id
        super().__init__(
            message,
            code="TASK_SCHEDULER_ERROR",
            details=details,
            cause=cause,
        )


class TaskExecutionError(AIProError):
    """Raised when task execution fails."""

    def __init__(
        self,
        message: str,
        *,
        task_id: Optional[str] = None,
        command: Optional[str] = None,
        return_code: Optional[int] = None,
        stdout: Optional[str] = None,
        stderr: Optional[str] = None,
        cause: Optional[Exception] = None,
    ) -> None:
        details = {}
        if task_id:
            details["task_id"] = task_id
        if command:
            details["command"] = command
        if return_code is not None:
            details["return_code"] = return_code
        if stdout:
            details["stdout"] = stdout[:1000]  # Truncate for logging
        if stderr:
            details["stderr"] = stderr[:1000]
        super().__init__(
            message,
            code="TASK_EXECUTION_ERROR",
            details=details,
            cause=cause,
        )


class WorkflowGenerationError(AIProError):
    """Raised when GitHub Actions workflow generation fails."""

    def __init__(
        self,
        message: str,
        *,
        workflow_type: Optional[str] = None,
        cause: Optional[Exception] = None,
    ) -> None:
        details = {}
        if workflow_type:
            details["workflow_type"] = workflow_type
        super().__init__(
            message,
            code="WORKFLOW_GENERATION_ERROR",
            details=details,
            cause=cause,
        )


class SystemCommandError(AIProError):
    """Raised when system command execution fails."""

    def __init__(
        self,
        message: str,
        *,
        command: Optional[str] = None,
        return_code: Optional[int] = None,
        stdout: Optional[str] = None,
        stderr: Optional[str] = None,
        cause: Optional[Exception] = None,
    ) -> None:
        details = {}
        if command:
            details["command"] = command
        if return_code is not None:
            details["return_code"] = return_code
        if stdout:
            details["stdout"] = stdout[:1000]
        if stderr:
            details["stderr"] = stderr[:1000]
        super().__init__(
            message,
            code="SYSTEM_COMMAND_ERROR",
            details=details,
            cause=cause,
        )


class ConfigurationError(AIProError):
    """Raised when configuration is invalid or missing."""

    def __init__(
        self,
        message: str,
        *,
        config_key: Optional[str] = None,
        config_file: Optional[str] = None,
        cause: Optional[Exception] = None,
    ) -> None:
        details = {}
        if config_key:
            details["config_key"] = config_key
        if config_file:
            details["config_file"] = config_file
        super().__init__(
            message,
            code="CONFIGURATION_ERROR",
            details=details,
            cause=cause,
        )


class ValidationError(AIProError):
    """Raised when input validation fails."""

    def __init__(
        self,
        message: str,
        *,
        field: Optional[str] = None,
        value: Optional[Any] = None,
        cause: Optional[Exception] = None,
    ) -> None:
        details = {}
        if field:
            details["field"] = field
        if value is not None:
            details["value"] = str(value)[:100]
        super().__init__(
            message,
            code="VALIDATION_ERROR",
            details=details,
            cause=cause,
        )
