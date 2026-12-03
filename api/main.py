"""
FastAPI REST API for AI_pro
Provides endpoints for PDF analysis, automation management, and system utilities.

Features:
- PDF analysis (sync/async) with multiple backends
- Task scheduling and management
- GitHub Actions workflow generation
- System utilities (backup, cleanup, health checks)
- Proper error handling with custom exceptions
- Request validation with Pydantic
- Dependency injection for testability
"""

from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

from pydantic import constr

from fastapi import (
    BackgroundTasks,
    Depends,
    FastAPI,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, HttpUrl

from shared.config import Settings, get_settings
from shared.exceptions import (
    AIProError,
    ConfigurationError,
    PDFExtractionError,
    PDFMetadataError,
    SystemCommandError,
    TaskExecutionError,
    TaskSchedulerError,
    ValidationError,
    WorkflowGenerationError,
)
from shared.logging import get_logger, setup_logging

# Import business logic modules
from pdf_analyzer.analyzer import PDFAnalyzer, PDFMetadata, TextAnalysis
from automation.automation import (
    AutomationTask,
    GitHubActionsGenerator,
    SystemAutomation,
    TaskExecution,
    TaskScheduler,
    TaskStatus,
    create_sample_config,
)


logger = get_logger(__name__)


# =============================================================================
# Dependency Injection
# =============================================================================

# Global instances (initialized in lifespan)
_pdf_analyzer: Optional[PDFAnalyzer] = None
_task_scheduler: Optional[TaskScheduler] = None
_settings: Optional[Settings] = None
_start_time: Optional[datetime] = None


def get_pdf_analyzer() -> PDFAnalyzer:
    """Get PDF analyzer instance."""
    if _pdf_analyzer is None:
        raise RuntimeError("PDF analyzer not initialized")
    return _pdf_analyzer


def get_task_scheduler() -> TaskScheduler:
    """Get task scheduler instance."""
    if _task_scheduler is None:
        raise RuntimeError("Task scheduler not initialized")
    return _task_scheduler


def get_app_settings() -> Settings:
    """Get application settings."""
    if _settings is None:
        raise RuntimeError("Settings not initialized")
    return _settings


# =============================================================================
# Pydantic Models
# =============================================================================

class PDFAnalysisRequest(BaseModel):
    """Request model for PDF analysis."""
    pdf_url: Optional[HttpUrl] = None
    extract_text: bool = True
    extract_metadata: bool = True
    analyze_text: bool = True
    summarize: bool = False
    max_summary_sentences: int = Field(default=5, ge=1, le=20)


class PDFAnalysisResponse(BaseModel):
    """Response model for PDF analysis."""
    task_id: str
    status: str
    message: str
    result: Optional[Dict[str, Any]] = None


class TaskCreateRequest(BaseModel):
    """Request model for creating automation task."""
    id: constr(regex=r"^[a-zA-Z0-9_-]+$", min_length=1, max_length=64)
    name: constr(min_length=1, max_length=128)
    description: str = Field(default="", max_length=512)
    schedule_type: str = Field(..., pattern=r"^(interval|daily|weekly|monthly|cron)$")
    schedule_value: str = Field(..., min_length=1, max_length=64)
    command: str = Field(..., min_length=1, max_length=512)
    working_dir: str = Field(default=".", max_length=256)
    enabled: bool = True
    max_retries: int = Field(default=3, ge=0, le=10)
    retry_delay: int = Field(default=60, ge=0, le=3600)
    timeout: int = Field(default=3600, ge=1, le=86400)
    environment: Dict[str, str] = Field(default_factory=dict)
    tags: List[str] = Field(default_factory=list)


class TaskResponse(BaseModel):
    """Response model for task operations."""
    task_id: str
    name: str
    status: str
    enabled: bool
    next_run: Optional[str] = None
    last_execution: Optional[Dict[str, Any]] = None


class TaskExecutionResponse(BaseModel):
    """Response model for task execution."""
    task_id: str
    task_name: str
    status: str
    start_time: str
    end_time: Optional[str] = None
    duration: Optional[float] = None
    output: str = ""
    error: str = ""
    retry_count: int = 0


class GitHubWorkflowRequest(BaseModel):
    """Request model for GitHub Actions workflow generation."""
    workflow_type: str = Field(..., pattern=r"^(python-ci|docker-ci|release)$")
    python_versions: List[str] = Field(default_factory=lambda: ["3.10", "3.11", "3.12"])
    image_name: str = Field(default="myapp", max_length=128)
    registry: str = Field(default="ghcr.io", max_length=128)
    dependencies: List[str] = Field(default_factory=lambda: ["requirements.txt"])
    test_command: str = Field(default="pytest", max_length=256)
    lint_command: str = Field(default="ruff check .", max_length=256)
    format_command: str = Field(default="ruff format --check .", max_length=256)
    type_check_command: str = Field(default="mypy .", max_length=256)
    publish: bool = False
    coverage_threshold: int = Field(default=80, ge=0, le=100)


class SystemCommandRequest(BaseModel):
    """Request model for system command execution."""
    command: str = Field(..., min_length=1, max_length=512)
    cwd: str = Field(default=".", max_length=256)
    timeout: int = Field(default=300, ge=1, le=3600)
    env: Dict[str, str] = Field(default_factory=dict)


class BackupRequest(BaseModel):
    """Request model for directory backup."""
    source: str = Field(..., min_length=1)
    destination: str = Field(..., min_length=1)
    exclude: List[str] = Field(default_factory=list)


class CleanupRequest(BaseModel):
    """Request model for cleanup operation."""
    directory: str = Field(..., min_length=1)
    pattern: str = Field(default="*.log", max_length=64)
    max_age_days: int = Field(default=30, ge=1, le=365)


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    timestamp: str
    version: str
    uptime_seconds: float
    components: Dict[str, str]


class ErrorResponse(BaseModel):
    """Error response model."""
    error: str
    code: str
    details: Dict[str, Any] = {}


# =============================================================================
# Exception Handlers
# =============================================================================

async def aipro_exception_handler(request: Request, exc: AIProError) -> JSONResponse:
    """Handle AIProError exceptions."""
    logger.error(
        "AIProError: %s (code=%s, details=%s)",
        exc.message,
        exc.code,
        exc.details,
    )
    return JSONResponse(
        status_code=_get_http_status_code(exc.code),
        content=ErrorResponse(
            error=exc.message,
            code=exc.code,
            details=exc.details,
        ).dict(),
    )


async def validation_exception_handler(request: Request, exc: ValidationError) -> JSONResponse:
    """Handle validation errors."""
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=ErrorResponse(
            error=exc.message,
            code=exc.code,
            details=exc.details,
        ).dict(),
    )


async def http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    """Handle HTTP exceptions."""
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            error=exc.detail,
            code="HTTP_ERROR",
            details={"status_code": exc.status_code},
        ).dict(),
    )


async def general_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handle unexpected exceptions."""
    logger.exception("Unexpected error: %s", exc)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=ErrorResponse(
            error="Internal server error",
            code="INTERNAL_ERROR",
            details={},
        ).dict(),
    )


def _get_http_status_code(error_code: str) -> int:
    """Map error codes to HTTP status codes."""
    mapping = {
        "VALIDATION_ERROR": status.HTTP_422_UNPROCESSABLE_ENTITY,
        "CONFIGURATION_ERROR": status.HTTP_500_INTERNAL_SERVER_ERROR,
        "PDF_EXTRACTION_ERROR": status.HTTP_500_INTERNAL_SERVER_ERROR,
        "PDF_METADATA_ERROR": status.HTTP_500_INTERNAL_SERVER_ERROR,
        "TEXT_ANALYSIS_ERROR": status.HTTP_500_INTERNAL_SERVER_ERROR,
        "TASK_SCHEDULER_ERROR": status.HTTP_400_BAD_REQUEST,
        "TASK_EXECUTION_ERROR": status.HTTP_500_INTERNAL_SERVER_ERROR,
        "WORKFLOW_GENERATION_ERROR": status.HTTP_400_BAD_REQUEST,
        "SYSTEM_COMMAND_ERROR": status.HTTP_500_INTERNAL_SERVER_ERROR,
        "INTERNAL_ERROR": status.HTTP_500_INTERNAL_SERVER_ERROR,
    }
    return mapping.get(error_code, status.HTTP_500_INTERNAL_SERVER_ERROR)


# =============================================================================
# Lifespan
# =============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    global _pdf_analyzer, _task_scheduler, _settings, _start_time

    # Startup
    _settings = get_settings()
    setup_logging(level=getattr(logging, _settings.log_level.upper()))

    logger.info("Starting AI_pro API v%s", _settings.app_version)

    _pdf_analyzer = PDFAnalyzer(backend=_settings.pdf_default_backend)
    _task_scheduler = TaskScheduler(_settings.automation_config_path)

    if _settings.automation_enabled:
        _task_scheduler.start()

    _start_time = datetime.now()
    logger.info("AI_pro API started successfully")

    yield

    # Shutdown
    logger.info("Shutting down AI_pro API...")
    if _task_scheduler:
        _task_scheduler.stop()
    logger.info("AI_pro API stopped")


# =============================================================================
# FastAPI App
# =============================================================================

app = FastAPI(
    title="AI_pro API",
    description="Professional REST API for PDF analysis, automation, and system utilities",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Exception handlers
app.add_exception_handler(AIProError, aipro_exception_handler)
app.add_exception_handler(ValidationError, validation_exception_handler)
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(Exception, general_exception_handler)


# =============================================================================
# Health Check
# =============================================================================

@app.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check(settings: Settings = Depends(get_app_settings)) -> HealthResponse:
    """Health check endpoint."""
    uptime = (datetime.now() - _start_time).total_seconds() if _start_time else 0

    return HealthResponse(
        status="healthy",
        timestamp=datetime.now().isoformat(),
        version=settings.app_version,
        uptime_seconds=uptime,
        components={
            "pdf_analyzer": "ready",
            "task_scheduler": "running" if _task_scheduler and _task_scheduler.running else "stopped",
            "api": "ready",
        },
    )


# =============================================================================
# PDF Analysis Endpoints
# =============================================================================

@app.post(
    "/api/v1/pdf/analyze",
    response_model=PDFAnalysisResponse,
    status_code=status.HTTP_200_OK,
    tags=["PDF Analysis"],
)
async def analyze_pdf(
    background_tasks: BackgroundTasks,
    file: Optional[UploadFile] = File(None),
    pdf_url: Optional[str] = Form(None),
    extract_text: bool = Form(True),
    extract_metadata: bool = Form(True),
    analyze_text: bool = Form(True),
    summarize: bool = Form(False),
    max_summary_sentences: int = Form(5),
    analyzer: PDFAnalyzer = Depends(get_pdf_analyzer),
) -> PDFAnalysisResponse:
    """
    Analyze a PDF file (upload or URL).
    Returns task ID for async processing or immediate result for small files.
    """
    if not file and not pdf_url:
        raise ValidationError(
            "Either file or pdf_url required",
            field="file",
        )

    task_id = str(uuid4())

    if file:
        # Save uploaded file temporarily
        upload_dir = Path(_settings.pdf_upload_dir)
        upload_dir.mkdir(parents=True, exist_ok=True)
        file_path = upload_dir / f"{task_id}_{file.filename}"

        try:
            content = await file.read()
            if len(content) > _settings.pdf_max_file_size:
                raise ValidationError(
                    f"File too large. Max size: {_settings.pdf_max_file_size} bytes",
                    field="file",
                )

            with open(file_path, "wb") as buffer:
                buffer.write(content)

            # Process synchronously
            result = await _process_pdf(
                analyzer,
                str(file_path),
                extract_text,
                extract_metadata,
                analyze_text,
                summarize,
                max_summary_sentences,
            )

            # Cleanup
            try:
                file_path.unlink()
            except Exception:
                pass

            return PDFAnalysisResponse(
                task_id=task_id,
                status="completed",
                message="PDF analyzed successfully",
                result=result,
            )

        except ValidationError:
            raise
        except Exception as e:
            logger.exception("PDF analysis failed")
            raise PDFExtractionError(
                f"Failed to analyze PDF: {e}",
                file_path=str(file_path),
                cause=e,
            ) from e

    # URL processing not implemented yet
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="URL processing not yet implemented",
    )


@app.post(
    "/api/v1/pdf/analyze/async",
    response_model=PDFAnalysisResponse,
    status_code=status.HTTP_202_ACCEPTED,
    tags=["PDF Analysis"],
)
async def analyze_pdf_async(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    extract_text: bool = Form(True),
    extract_metadata: bool = Form(True),
    analyze_text: bool = Form(True),
    summarize: bool = Form(False),
    max_summary_sentences: int = Form(5),
    analyzer: PDFAnalyzer = Depends(get_pdf_analyzer),
) -> PDFAnalysisResponse:
    """
    Analyze a PDF file asynchronously.
    Returns task ID immediately, processes in background.
    """
    task_id = str(uuid4())

    # Save uploaded file
    upload_dir = Path(_settings.pdf_upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    file_path = upload_dir / f"{task_id}_{file.filename}"

    content = await file.read()
    if len(content) > _settings.pdf_max_file_size:
        raise ValidationError(
            f"File too large. Max size: {_settings.pdf_max_file_size} bytes",
            field="file",
        )

    with open(file_path, "wb") as buffer:
        buffer.write(content)

    # Add background task
    background_tasks.add_task(
        _process_pdf_background,
        task_id,
        str(file_path),
        extract_text,
        extract_metadata,
        analyze_text,
        summarize,
        max_summary_sentences,
        analyzer,
    )

    return PDFAnalysisResponse(
        task_id=task_id,
        status="processing",
        message="PDF analysis started in background",
    )


# In-memory store for async results (use Redis in production)
_async_results: Dict[str, Dict[str, Any]] = {}


async def _process_pdf_background(
    task_id: str,
    file_path: str,
    extract_text: bool,
    extract_metadata: bool,
    analyze_text: bool,
    summarize: bool,
    max_summary_sentences: int,
    analyzer: PDFAnalyzer,
) -> None:
    """Background task for PDF processing."""
    try:
        result = await _process_pdf(
            analyzer,
            file_path,
            extract_text,
            extract_metadata,
            analyze_text,
            summarize,
            max_summary_sentences,
        )
        _async_results[task_id] = {
            "status": "completed",
            "result": result,
            "completed_at": datetime.now().isoformat(),
        }
    except Exception as e:
        logger.exception("Background PDF processing failed for %s", task_id)
        _async_results[task_id] = {
            "status": "failed",
            "error": str(e),
            "completed_at": datetime.now().isoformat(),
        }
    finally:
        # Cleanup
        try:
            Path(file_path).unlink()
        except Exception:
            pass


async def _process_pdf(
    analyzer: PDFAnalyzer,
    file_path: str,
    extract_text: bool,
    extract_metadata: bool,
    analyze_text: bool,
    summarize: bool,
    max_summary_sentences: int,
) -> Dict[str, Any]:
    """Process PDF and return results."""
    result = {}

    if extract_metadata:
        metadata = analyzer.extract_metadata(file_path)
        result["metadata"] = {
            "filename": metadata.filename,
            "file_size": metadata.file_size,
            "page_count": metadata.page_count,
            "author": metadata.author,
            "title": metadata.title,
            "subject": metadata.subject,
            "creator": metadata.creator,
            "producer": metadata.producer,
            "creation_date": metadata.creation_date,
            "modification_date": metadata.modification_date,
            "extraction_date": metadata.extraction_date,
        }

    if extract_text or analyze_text or summarize:
        text = analyzer.extract_text(file_path)
        if extract_text:
            result["text"] = text

        if analyze_text:
            analysis = analyzer.analyze_text(text)
            result["analysis"] = {
                "total_characters": analysis.total_characters,
                "total_words": analysis.total_words,
                "total_sentences": analysis.total_sentences,
                "total_paragraphs": analysis.total_paragraphs,
                "avg_words_per_sentence": analysis.avg_words_per_sentence,
                "avg_sentences_per_paragraph": analysis.avg_sentences_per_paragraph,
                "language": analysis.language,
                "readability_score": analysis.readability_score,
                "top_keywords": analysis.top_keywords,
                "word_frequency": analysis.word_frequency,
            }

        if summarize:
            summary = analyzer.summarize(text, max_summary_sentences)
            result["summary"] = summary

    return result


@app.get(
    "/api/v1/pdf/analyze/{task_id}",
    response_model=PDFAnalysisResponse,
    tags=["PDF Analysis"],
)
async def get_analysis_result(task_id: str) -> PDFAnalysisResponse:
    """Get async analysis result."""
    if task_id not in _async_results:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )

    result = _async_results[task_id]
    return PDFAnalysisResponse(
        task_id=task_id,
        status=result["status"],
        message=(
            "Analysis completed"
            if result["status"] == "completed"
            else f"Failed: {result.get('error', 'Unknown error')}"
        ),
        result=result.get("result"),
    )


# =============================================================================
# Automation Endpoints
# =============================================================================

@app.post(
    "/api/v1/automation/tasks",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Automation"],
)
async def create_task(
    task: TaskCreateRequest,
    scheduler: TaskScheduler = Depends(get_task_scheduler),
) -> TaskResponse:
    """Create a new automation task."""
    automation_task = AutomationTask(
        id=task.id,
        name=task.name,
        description=task.description,
        schedule_type=task.schedule_type,
        schedule_value=task.schedule_value,
        command=task.command,
        working_dir=task.working_dir,
        enabled=task.enabled,
        max_retries=task.max_retries,
        retry_delay=task.retry_delay,
        timeout=task.timeout,
        environment=task.environment,
        tags=task.tags,
    )

    scheduler.add_task(automation_task)

    status_info = scheduler.get_task_status(task.id)
    return TaskResponse(
        task_id=task.id,
        name=task.name,
        status="enabled" if task.enabled else "disabled",
        enabled=task.enabled,
        next_run=status_info.get("next_run"),
        last_execution=status_info.get("last_execution"),
    )


@app.get(
    "/api/v1/automation/tasks",
    response_model=List[TaskResponse],
    tags=["Automation"],
)
async def list_tasks(
    scheduler: TaskScheduler = Depends(get_task_scheduler),
) -> List[TaskResponse]:
    """List all automation tasks."""
    tasks = []
    for task in scheduler.tasks.values():
        status_info = scheduler.get_task_status(task.id)
        tasks.append(TaskResponse(
            task_id=task.id,
            name=task.name,
            status="enabled" if task.enabled else "disabled",
            enabled=task.enabled,
            next_run=status_info.get("next_run"),
            last_execution=status_info.get("last_execution"),
        ))
    return tasks


@app.get(
    "/api/v1/automation/tasks/{task_id}",
    response_model=TaskResponse,
    tags=["Automation"],
)
async def get_task(
    task_id: str,
    scheduler: TaskScheduler = Depends(get_task_scheduler),
) -> TaskResponse:
    """Get a specific automation task."""
    if task_id not in scheduler.tasks:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )

    task = scheduler.tasks[task_id]
    status_info = scheduler.get_task_status(task_id)
    return TaskResponse(
        task_id=task.id,
        name=task.name,
        status="enabled" if task.enabled else "disabled",
        enabled=task.enabled,
        next_run=status_info.get("next_run"),
        last_execution=status_info.get("last_execution"),
    )


@app.put(
    "/api/v1/automation/tasks/{task_id}/enable",
    response_model=Dict[str, str],
    tags=["Automation"],
)
async def enable_task(
    task_id: str,
    scheduler: TaskScheduler = Depends(get_task_scheduler),
) -> Dict[str, str]:
    """Enable an automation task."""
    if task_id not in scheduler.tasks:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )

    scheduler.enable_task(task_id, True)
    return {"message": f"Task {task_id} enabled"}


@app.put(
    "/api/v1/automation/tasks/{task_id}/disable",
    response_model=Dict[str, str],
    tags=["Automation"],
)
async def disable_task(
    task_id: str,
    scheduler: TaskScheduler = Depends(get_task_scheduler),
) -> Dict[str, str]:
    """Disable an automation task."""
    if task_id not in scheduler.tasks:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )

    scheduler.enable_task(task_id, False)
    return {"message": f"Task {task_id} disabled"}


@app.delete(
    "/api/v1/automation/tasks/{task_id}",
    response_model=Dict[str, str],
    tags=["Automation"],
)
async def delete_task(
    task_id: str,
    scheduler: TaskScheduler = Depends(get_task_scheduler),
) -> Dict[str, str]:
    """Delete an automation task."""
    if task_id not in scheduler.tasks:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )

    scheduler.remove_task(task_id)
    return {"message": f"Task {task_id} deleted"}


@app.post(
    "/api/v1/automation/tasks/{task_id}/run",
    response_model=TaskExecutionResponse,
    tags=["Automation"],
)
async def run_task_now(
    task_id: str,
    scheduler: TaskScheduler = Depends(get_task_scheduler),
) -> TaskExecutionResponse:
    """Manually trigger a task execution."""
    if task_id not in scheduler.tasks:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )

    execution = scheduler.run_task_now(task_id)
    return TaskExecutionResponse(
        task_id=execution.task_id,
        task_name=execution.task_name,
        status=execution.status.value,
        start_time=execution.start_time,
        end_time=execution.end_time,
        duration=execution.duration,
        output=execution.output[:500] if execution.output else "",
        error=execution.error[:500] if execution.error else "",
        retry_count=execution.retry_count,
    )


@app.get(
    "/api/v1/automation/tasks/{task_id}/history",
    response_model=List[TaskExecutionResponse],
    tags=["Automation"],
)
async def get_task_history(
    task_id: str,
    limit: int = 50,
    scheduler: TaskScheduler = Depends(get_task_scheduler),
) -> List[TaskExecutionResponse]:
    """Get task execution history."""
    if task_id not in scheduler.tasks:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )

    history = scheduler.get_execution_history(task_id, limit)
    return [
        TaskExecutionResponse(
            task_id=e.task_id,
            task_name=e.task_name,
            status=e.status.value,
            start_time=e.start_time,
            end_time=e.end_time,
            duration=e.duration,
            output=e.output[:200] if e.output else "",
            error=e.error[:200] if e.error else "",
            retry_count=e.retry_count,
        )
        for e in history
    ]


# =============================================================================
# GitHub Actions Endpoints
# =============================================================================

@app.post(
    "/api/v1/github-actions/generate",
    response_model=Dict[str, Any],
    tags=["GitHub Actions"],
)
async def generate_workflow(
    request: GitHubWorkflowRequest,
) -> Dict[str, Any]:
    """Generate a GitHub Actions workflow."""
    generator = GitHubActionsGenerator()

    try:
        if request.workflow_type == "python-ci":
            workflow = generator.generate_python_ci(
                python_versions=request.python_versions,
                dependencies=request.dependencies,
                test_command=request.test_command,
                lint_command=request.lint_command,
                format_command=request.format_command,
                type_check_command=request.type_check_command,
                publish=request.publish,
                coverage_threshold=request.coverage_threshold,
            )
        elif request.workflow_type == "docker-ci":
            workflow = generator.generate_docker_ci(
                image_name=request.image_name,
                registry=request.registry,
            )
        elif request.workflow_type == "release":
            workflow = generator.generate_release_workflow()
        else:
            raise ValidationError(
                f"Invalid workflow type: {request.workflow_type}",
                field="workflow_type",
            )
    except Exception as e:
        logger.exception("Workflow generation failed")
        raise WorkflowGenerationError(
            f"Failed to generate workflow: {e}",
            workflow_type=request.workflow_type,
            cause=e,
        ) from e

    return {
        "workflow_type": request.workflow_type,
        "content": workflow,
        "filename": f".github/workflows/{request.workflow_type}.yml",
    }


# =============================================================================
# System Endpoints
# =============================================================================

@app.post(
    "/api/v1/system/command",
    response_model=Dict[str, Any],
    tags=["System"],
)
async def run_system_command(
    request: SystemCommandRequest,
) -> Dict[str, Any]:
    """Run a system command."""
    result = SystemAutomation.run_command(
        request.command,
        request.cwd,
        request.timeout,
        request.env,
    )
    return result


@app.post(
    "/api/v1/system/backup",
    response_model=Dict[str, str],
    tags=["System"],
)
async def backup_directory(
    request: BackupRequest,
) -> Dict[str, str]:
    """Create a directory backup."""
    try:
        success = SystemAutomation.backup_directory(
            request.source,
            request.destination,
            request.exclude,
        )
        if success:
            return {"message": "Backup created successfully"}
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Backup failed",
            )
    except SystemCommandError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        ) from e


@app.post(
    "/api/v1/system/cleanup",
    response_model=Dict[str, int],
    tags=["System"],
)
async def cleanup_old_files(
    request: CleanupRequest,
) -> Dict[str, int]:
    """Clean old files."""
    try:
        cleaned = SystemAutomation.clean_old_files(
            request.directory,
            request.pattern,
            request.max_age_days,
        )
        return {"cleaned_files": cleaned}
    except SystemCommandError as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e),
        ) from e


@app.get(
    "/api/v1/system/health",
    response_model=Dict[str, Any],
    tags=["System"],
)
async def system_health() -> Dict[str, Any]:
    """Get system health information."""
    return SystemAutomation.health_check()


# =============================================================================
# Root Endpoint
# =============================================================================

@app.get("/", tags=["Root"])
async def root(settings: Settings = Depends(get_app_settings)) -> Dict[str, Any]:
    """Root endpoint with API information."""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "description": "Professional REST API for PDF analysis, automation, and system utilities",
        "docs": "/docs",
        "health": "/health",
        "endpoints": {
            "pdf_analysis": "/api/v1/pdf/analyze",
            "automation": "/api/v1/automation/tasks",
            "github_actions": "/api/v1/github-actions/generate",
            "system": "/api/v1/system",
        },
    }


# =============================================================================
# Main
# =============================================================================

if __name__ == "__main__":
    import uvicorn
    import logging

    settings = get_settings()
    setup_logging(level=getattr(logging, settings.log_level.upper()))

    uvicorn.run(
        "api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        workers=settings.api_workers,
        reload=settings.debug,
    )
