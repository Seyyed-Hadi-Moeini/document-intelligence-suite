"""
FastAPI REST API for AI_pro
Provides endpoints for PDF analysis, automation management, and system utilities.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, BackgroundTasks, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel, Field, HttpUrl
from typing import List, Optional, Dict, Any
from datetime import datetime
from pathlib import Path
import uuid
import os
import shutil
import tempfile
import asyncio
import logging

# Import our modules
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from pdf_analyzer.analyzer import PDFAnalyzer, PDFMetadata, TextAnalysis
from automation.automation import (
    TaskScheduler, AutomationTask, TaskExecution, TaskStatus,
    GitHubActionsGenerator, SystemAutomation, create_sample_config
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global instances
pdf_analyzer = PDFAnalyzer(backend="pypdf")
task_scheduler = TaskScheduler()
scheduler_started = False

# Data models
class PDFAnalysisRequest(BaseModel):
    """Request model for PDF analysis."""
    pdf_url: Optional[HttpUrl] = None
    extract_text: bool = True
    extract_metadata: bool = True
    analyze_text: bool = True
    summarize: bool = False
    max_summary_sentences: int = 5


class PDFAnalysisResponse(BaseModel):
    """Response model for PDF analysis."""
    task_id: str
    status: str
    message: str
    result: Optional[Dict[str, Any]] = None


class TaskCreateRequest(BaseModel):
    """Request model for creating automation task."""
    id: str = Field(..., pattern=r'^[a-zA-Z0-9_-]+$')
    name: str
    description: str
    schedule_type: str = Field(..., pattern=r'^(interval|daily|weekly|monthly|cron)$')
    schedule_value: str
    command: str
    working_dir: str = "."
    enabled: bool = True
    max_retries: int = 3
    retry_delay: int = 60
    timeout: int = 3600
    environment: Dict[str, str] = {}
    tags: List[str] = []


class TaskResponse(BaseModel):
    """Response model for task operations."""
    task_id: str
    name: str
    status: str
    enabled: bool
    next_run: Optional[str] = None
    last_execution: Optional[Dict[str, Any]] = None


class GitHubWorkflowRequest(BaseModel):
    """Request model for GitHub Actions workflow generation."""
    workflow_type: str = Field(..., pattern=r'^(python-ci|docker-ci|release)$')
    python_versions: List[str] = ["3.10", "3.11", "3.12"]
    image_name: str = "myapp"
    registry: str = "ghcr.io"
    dependencies: List[str] = ["requirements.txt"]
    test_command: str = "pytest"
    lint_command: str = "ruff check ."
    format_command: str = "ruff format --check ."
    type_check_command: str = "mypy ."
    publish: bool = False


class SystemCommandRequest(BaseModel):
    """Request model for system command execution."""
    command: str
    cwd: str = "."
    timeout: int = 300


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    timestamp: str
    version: str
    uptime_seconds: float
    components: Dict[str, str]


# Startup and shutdown events
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    global scheduler_started
    logger.info("Starting AI_pro API...")
    task_scheduler.start()
    scheduler_started = True
    logger.info("Task scheduler started")
    yield
    logger.info("Shutting down AI_pro API...")
    task_scheduler.stop()
    scheduler_started = False


# Create FastAPI app
app = FastAPI(
    title="AI_pro API",
    description="Professional REST API for PDF analysis, automation, and system utilities",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Startup time
start_time = datetime.now()


# Health check endpoint
@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        timestamp=datetime.now().isoformat(),
        version="1.0.0",
        uptime_seconds=(datetime.now() - start_time).total_seconds(),
        components={
            "pdf_analyzer": "ready",
            "task_scheduler": "running" if scheduler_started else "stopped",
            "api": "ready"
        }
    )


# PDF Analysis endpoints
@app.post("/api/v1/pdf/analyze", response_model=PDFAnalysisResponse)
async def analyze_pdf(
    background_tasks: BackgroundTasks,
    file: Optional[UploadFile] = File(None),
    pdf_url: Optional[str] = Form(None),
    extract_text: bool = Form(True),
    extract_metadata: bool = Form(True),
    analyze_text: bool = Form(True),
    summarize: bool = Form(False),
    max_summary_sentences: int = Form(5)
):
    """
    Analyze a PDF file (upload or URL).
    Returns task ID for async processing or immediate result for small files.
    """
    task_id = str(uuid.uuid4())

    if file:
        # Save uploaded file temporarily
        temp_dir = Path(tempfile.gettempdir()) / "ai_pro_uploads"
        temp_dir.mkdir(exist_ok=True)
        file_path = temp_dir / f"{task_id}_{file.filename}"

        try:
            with open(file_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)

            # Process synchronously for now (can be made async with background_tasks)
            result = await process_pdf(
                str(file_path),
                extract_text,
                extract_metadata,
                analyze_text,
                summarize,
                max_summary_sentences
            )

            # Cleanup
            try:
                file_path.unlink()
            except:
                pass

            return PDFAnalysisResponse(
                task_id=task_id,
                status="completed",
                message="PDF analyzed successfully",
                result=result
            )

        except Exception as e:
            logger.error(f"PDF analysis failed: {e}")
            raise HTTPException(status_code=500, detail=str(e))

    elif pdf_url:
        # For URL, we'd download first - simplified for now
        raise HTTPException(status_code=501, detail="URL processing not yet implemented")

    else:
        raise HTTPException(status_code=400, detail="Either file or pdf_url required")


async def process_pdf(
    file_path: str,
    extract_text: bool,
    extract_metadata: bool,
    analyze_text: bool,
    summarize: bool,
    max_summary_sentences: int
) -> Dict[str, Any]:
    """Process PDF and return results."""
    result = {}

    if extract_metadata:
        metadata = pdf_analyzer.extract_metadata(file_path)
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
            "extraction_date": metadata.extraction_date
        }

    if extract_text or analyze_text or summarize:
        text = pdf_analyzer.extract_text(file_path)
        if extract_text:
            result["text"] = text

        if analyze_text:
            analysis = pdf_analyzer.analyze_text(text)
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
                "word_frequency": analysis.word_frequency
            }

        if summarize:
            summary = pdf_analyzer.summarize(text, max_summary_sentences)
            result["summary"] = summary

    return result


@app.post("/api/v1/pdf/analyze/async", response_model=PDFAnalysisResponse)
async def analyze_pdf_async(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    extract_text: bool = Form(True),
    extract_metadata: bool = Form(True),
    analyze_text: bool = Form(True),
    summarize: bool = Form(False),
    max_summary_sentences: int = Form(5)
):
    """
    Analyze a PDF file asynchronously.
    Returns task ID immediately, processes in background.
    """
    task_id = str(uuid.uuid4())

    # Save uploaded file
    temp_dir = Path(tempfile.gettempdir()) / "ai_pro_uploads"
    temp_dir.mkdir(exist_ok=True)
    file_path = temp_dir / f"{task_id}_{file.filename}"

    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Add background task
    background_tasks.add_task(
        process_pdf_background,
        task_id,
        str(file_path),
        extract_text,
        extract_metadata,
        analyze_text,
        summarize,
        max_summary_sentences
    )

    return PDFAnalysisResponse(
        task_id=task_id,
        status="processing",
        message="PDF analysis started in background"
    )


# Store for async results (in production, use Redis or database)
async_results: Dict[str, Dict[str, Any]] = {}


async def process_pdf_background(
    task_id: str,
    file_path: str,
    extract_text: bool,
    extract_metadata: bool,
    analyze_text: bool,
    summarize: bool,
    max_summary_sentences: int
):
    """Background task for PDF processing."""
    try:
        result = await process_pdf(
            file_path,
            extract_text,
            extract_metadata,
            analyze_text,
            summarize,
            max_summary_sentences
        )
        async_results[task_id] = {
            "status": "completed",
            "result": result,
            "completed_at": datetime.now().isoformat()
        }
    except Exception as e:
        async_results[task_id] = {
            "status": "failed",
            "error": str(e),
            "completed_at": datetime.now().isoformat()
        }
    finally:
        # Cleanup
        try:
            Path(file_path).unlink()
        except:
            pass


@app.get("/api/v1/pdf/analyze/{task_id}", response_model=PDFAnalysisResponse)
async def get_analysis_result(task_id: str):
    """Get async analysis result."""
    if task_id not in async_results:
        raise HTTPException(status_code=404, detail="Task not found")

    result = async_results[task_id]
    return PDFAnalysisResponse(
        task_id=task_id,
        status=result["status"],
        message="Analysis completed" if result["status"] == "completed" else f"Failed: {result.get('error', 'Unknown error')}",
        result=result.get("result")
    )


# Automation endpoints
@app.post("/api/v1/automation/tasks", response_model=TaskResponse)
async def create_task(task: TaskCreateRequest):
    """Create a new automation task."""
    if task.id in task_scheduler.tasks:
        raise HTTPException(status_code=400, detail="Task ID already exists")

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
        tags=task.tags
    )

    task_scheduler.add_task(automation_task)

    status = task_scheduler.get_task_status(task.id)
    return TaskResponse(
        task_id=task.id,
        name=task.name,
        status="enabled" if task.enabled else "disabled",
        enabled=task.enabled,
        next_run=status.get("next_run"),
        last_execution=status.get("last_execution")
    )


@app.get("/api/v1/automation/tasks", response_model=List[TaskResponse])
async def list_tasks():
    """List all automation tasks."""
    tasks = []
    for task in task_scheduler.tasks.values():
        status = task_scheduler.get_task_status(task.id)
        tasks.append(TaskResponse(
            task_id=task.id,
            name=task.name,
            status="enabled" if task.enabled else "disabled",
            enabled=task.enabled,
            next_run=status.get("next_run"),
            last_execution=status.get("last_execution")
        ))
    return tasks


@app.get("/api/v1/automation/tasks/{task_id}", response_model=TaskResponse)
async def get_task(task_id: str):
    """Get a specific automation task."""
    if task_id not in task_scheduler.tasks:
        raise HTTPException(status_code=404, detail="Task not found")

    task = task_scheduler.tasks[task_id]
    status = task_scheduler.get_task_status(task_id)
    return TaskResponse(
        task_id=task.id,
        name=task.name,
        status="enabled" if task.enabled else "disabled",
        enabled=task.enabled,
        next_run=status.get("next_run"),
        last_execution=status.get("last_execution")
    )


@app.put("/api/v1/automation/tasks/{task_id}/enable")
async def enable_task(task_id: str):
    """Enable an automation task."""
    if task_id not in task_scheduler.tasks:
        raise HTTPException(status_code=404, detail="Task not found")

    task_scheduler.enable_task(task_id, True)
    return {"message": f"Task {task_id} enabled"}


@app.put("/api/v1/automation/tasks/{task_id}/disable")
async def disable_task(task_id: str):
    """Disable an automation task."""
    if task_id not in task_scheduler.tasks:
        raise HTTPException(status_code=404, detail="Task not found")

    task_scheduler.enable_task(task_id, False)
    return {"message": f"Task {task_id} disabled"}


@app.delete("/api/v1/automation/tasks/{task_id}")
async def delete_task(task_id: str):
    """Delete an automation task."""
    if task_id not in task_scheduler.tasks:
        raise HTTPException(status_code=404, detail="Task not found")

    task_scheduler.remove_task(task_id)
    return {"message": f"Task {task_id} deleted"}


@app.post("/api/v1/automation/tasks/{task_id}/run")
async def run_task_now(task_id: str):
    """Manually trigger a task execution."""
    if task_id not in task_scheduler.tasks:
        raise HTTPException(status_code=404, detail="Task not found")

    execution = task_scheduler.run_task_now(task_id)
    return {
        "task_id": execution.task_id,
        "task_name": execution.task_name,
        "status": execution.status.value,
        "start_time": execution.start_time,
        "end_time": execution.end_time,
        "duration": execution.duration,
        "output": execution.output[:500] if execution.output else "",
        "error": execution.error[:500] if execution.error else ""
    }


@app.get("/api/v1/automation/tasks/{task_id}/history")
async def get_task_history(task_id: str, limit: int = 50):
    """Get task execution history."""
    if task_id not in task_scheduler.tasks:
        raise HTTPException(status_code=404, detail="Task not found")

    history = task_scheduler.get_execution_history(task_id, limit)
    return [
        {
            "task_id": e.task_id,
            "task_name": e.task_name,
            "status": e.status.value,
            "start_time": e.start_time,
            "end_time": e.end_time,
            "duration": e.duration,
            "output": e.output[:200] if e.output else "",
            "error": e.error[:200] if e.error else "",
            "retry_count": e.retry_count
        }
        for e in history
    ]


# GitHub Actions endpoints
@app.post("/api/v1/github-actions/generate")
async def generate_workflow(request: GitHubWorkflowRequest):
    """Generate a GitHub Actions workflow."""
    generator = GitHubActionsGenerator()

    if request.workflow_type == "python-ci":
        workflow = generator.generate_python_ci(
            python_versions=request.python_versions,
            dependencies=request.dependencies,
            test_command=request.test_command,
            lint_command=request.lint_command,
            format_command=request.format_command,
            type_check_command=request.type_check_command,
            publish=request.publish
        )
    elif request.workflow_type == "docker-ci":
        workflow = generator.generate_docker_ci(
            image_name=request.image_name,
            registry=request.registry
        )
    elif request.workflow_type == "release":
        workflow = generator.generate_release_workflow()
    else:
        raise HTTPException(status_code=400, detail="Invalid workflow type")

    return {
        "workflow_type": request.workflow_type,
        "content": workflow,
        "filename": f".github/workflows/{request.workflow_type}.yml"
    }


# System endpoints
@app.post("/api/v1/system/command")
async def run_system_command(request: SystemCommandRequest):
    """Run a system command."""
    result = SystemAutomation.run_command(request.command, request.cwd, request.timeout)
    return result


@app.post("/api/v1/system/backup")
async def backup_directory(source: str = Form(...), destination: str = Form(...)):
    """Create a directory backup."""
    success = SystemAutomation.backup_directory(source, destination)
    if success:
        return {"message": "Backup created successfully"}
    else:
        raise HTTPException(status_code=500, detail="Backup failed")


@app.post("/api/v1/system/cleanup")
async def cleanup_old_files(
    directory: str = Form(...),
    pattern: str = Form("*.log"),
    max_age_days: int = Form(30)
):
    """Clean old files."""
    cleaned = SystemAutomation.clean_old_files(directory, pattern, max_age_days)
    return {"cleaned_files": cleaned}


@app.get("/api/v1/system/health")
async def system_health():
    """Get system health information."""
    checks = {
        "disk_space": SystemAutomation.run_command("df -h /"),
        "memory": SystemAutomation.run_command("free -h"),
        "cpu_load": SystemAutomation.run_command("uptime"),
        "processes": SystemAutomation.run_command("ps aux --sort=-%cpu | head -10")
    }
    return checks


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": "AI_pro API",
        "version": "1.0.0",
        "description": "Professional REST API for PDF analysis, automation, and system utilities",
        "docs": "/docs",
        "health": "/health",
        "endpoints": {
            "pdf_analysis": "/api/v1/pdf/analyze",
            "automation": "/api/v1/automation/tasks",
            "github_actions": "/api/v1/github-actions/generate",
            "system": "/api/v1/system"
        }
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
