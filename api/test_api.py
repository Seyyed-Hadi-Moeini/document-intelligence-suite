"""
Test suite for AI_pro API.
Comprehensive unit tests with pytest.
"""

import sys
import json
from datetime import datetime
from pathlib import Path
from unittest.mock import patch, MagicMock, AsyncMock

import pytest
from fastapi.testclient import TestClient

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from api.main import (
        app,
        _pdf_analyzer,
        _task_scheduler,
        _settings,
        _start_time,
        get_pdf_analyzer,
        get_task_scheduler,
        get_app_settings,
    )
    from pdf_analyzer.analyzer import PDFAnalyzer
    from automation.automation import TaskScheduler
    from shared.config import Settings
except ImportError as e:
    print(f"Import error: {e}")
    sys.exit(1)

client = TestClient(app)


def initialize_app():
    """Initialize global app instances for testing."""
    import api.main as main_module
    import tempfile
    
    # Use a writable temp directory for uploads
    upload_dir = Path(tempfile.gettempdir()) / "ai_pro_test_uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)
    
    main_module._settings = Settings(
        app_name="AI_pro",
        app_version="1.0.0",
        debug=True,
        environment="test",
        pdf_default_backend="pypdf",
        pdf_upload_dir=str(upload_dir),
        pdf_max_file_size=1024 * 1024,
        automation_config_path="automation/automation_config.json",
        automation_enabled=False,
    )
    main_module._pdf_analyzer = PDFAnalyzer(backend=main_module._settings.pdf_default_backend)
    main_module._task_scheduler = TaskScheduler(main_module._settings.automation_config_path)
    main_module._start_time = datetime.now()


# Initialize app before tests
initialize_app()


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
def mock_settings():
    """Mock settings for testing."""
    return Settings(
        app_name="AI_pro",
        app_version="1.0.0",
        debug=True,
        environment="test",
        pdf_default_backend="pypdf",
        pdf_upload_dir="/tmp/test_uploads",
        pdf_max_file_size=1024 * 1024,
        automation_config_path="automation/automation_config.json",
        automation_enabled=False,
    )


# =============================================================================
# Health Check Tests
# =============================================================================

def test_health_check() -> None:
    """Test health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "timestamp" in data
    assert "version" in data
    assert "uptime_seconds" in data
    assert "components" in data
    assert data["components"]["pdf_analyzer"] == "ready"
    assert data["components"]["api"] == "ready"


def test_root_endpoint() -> None:
    """Test root endpoint."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "AI_pro"
    assert "version" in data
    assert "endpoints" in data
    assert "pdf_analysis" in data["endpoints"]
    assert "automation" in data["endpoints"]


# =============================================================================
# PDF Analysis Tests
# =============================================================================

@patch("api.main.get_pdf_analyzer")
def test_analyze_pdf_no_file_no_url(mock_get_analyzer) -> None:
    """Test analyze_pdf with no file and no URL."""
    response = client.post("/api/v1/pdf/analyze")
    assert response.status_code == 422  # Validation error


@patch("api.main.get_pdf_analyzer")
def test_analyze_pdf_with_file(mock_get_analyzer) -> None:
    """Test analyze_pdf with file upload."""
    mock_analyzer = MagicMock()
    mock_analyzer.extract_metadata.return_value = MagicMock(
        filename="test.pdf",
        file_size=1024,
        page_count=1,
        author="Test Author",
        title="Test Title",
        subject=None,
        creator=None,
        producer=None,
        creation_date=None,
        modification_date=None,
        extraction_date="2024-01-01T00:00:00",
    )
    mock_analyzer.extract_text.return_value = "Test content"
    mock_analyzer.analyze_text.return_value = MagicMock(
        total_characters=12,
        total_words=2,
        total_sentences=1,
        total_paragraphs=1,
        avg_words_per_sentence=2.0,
        avg_sentences_per_paragraph=1.0,
        language="english",
        readability_score=50.0,
        top_keywords=["test", "content"],
        word_frequency={"test": 1, "content": 1},
    )
    mock_get_analyzer.return_value = mock_analyzer

    # Create a test file - use a minimal valid PDF header
    # This is a minimal PDF that pypdf can parse
    minimal_pdf = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >>\nendobj\nxref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000058 00000 n \n0000000115 00000 n \ntrailer\n<< /Size 4 /Root 1 0 R >>\nstartxref\n149\n%%EOF"
    files = {"file": ("test.pdf", minimal_pdf, "application/pdf")}
    response = client.post("/api/v1/pdf/analyze", files=files)

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "completed"
    assert "result" in data


@patch("api.main.get_pdf_analyzer")
def test_analyze_pdf_async(mock_get_analyzer) -> None:
    """Test async PDF analysis."""
    mock_analyzer = MagicMock()
    mock_get_analyzer.return_value = mock_analyzer

    files = {"file": ("test.pdf", b"fake pdf content", "application/pdf")}
    response = client.post("/api/v1/pdf/analyze/async", files=files)

    assert response.status_code == 202
    data = response.json()
    assert data["status"] == "processing"
    assert "task_id" in data


def test_get_analysis_result_not_found() -> None:
    """Test getting result for non-existent task."""
    response = client.get("/api/v1/pdf/analyze/nonexistent-task-id")
    assert response.status_code == 404


# =============================================================================
# Automation Tests
# =============================================================================

def test_list_tasks() -> None:
    """Test listing automation tasks."""
    response = client.get("/api/v1/automation/tasks")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 3


def test_get_task() -> None:
    """Test getting a specific task."""
    response = client.get("/api/v1/automation/tasks/daily_backup")
    assert response.status_code == 200
    data = response.json()
    assert data["task_id"] == "daily_backup"
    assert data["name"] == "Daily Backup"


def test_get_nonexistent_task() -> None:
    """Test getting a non-existent task."""
    response = client.get("/api/v1/automation/tasks/nonexistent")
    assert response.status_code == 404


def test_enable_disable_task() -> None:
    """Test enabling and disabling a task."""
    # Disable
    response = client.put("/api/v1/automation/tasks/daily_backup/disable")
    assert response.status_code == 200

    # Check status
    response = client.get("/api/v1/automation/tasks/daily_backup")
    assert response.status_code == 200
    data = response.json()
    assert data["enabled"] is False

    # Enable
    response = client.put("/api/v1/automation/tasks/daily_backup/enable")
    assert response.status_code == 200

    # Check status
    response = client.get("/api/v1/automation/tasks/daily_backup")
    assert response.status_code == 200
    data = response.json()
    assert data["enabled"] is True


def test_run_task() -> None:
    """Test running a task manually."""
    # Mock subprocess.run to avoid actual command execution
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(
            returncode=0,
            stdout="OK",
            stderr="",
        )
        response = client.post("/api/v1/automation/tasks/hourly_health_check/run")
    
    assert response.status_code == 200
    data = response.json()
    assert "task_id" in data
    assert "status" in data
    assert data["status"] in ["completed", "failed"]


def test_get_task_history() -> None:
    """Test getting task history."""
    response = client.get("/api/v1/automation/tasks/hourly_health_check/history")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)


def test_create_task() -> None:
    """Test creating a new task."""
    response = client.post(
        "/api/v1/automation/tasks",
        json={
            "id": "test_task_new",
            "name": "Test Task New",
            "description": "A test task",
            "schedule_type": "interval",
            "schedule_value": "5m",
            "command": "echo 'test'",
            "enabled": True,
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["task_id"] == "test_task_new"
    assert data["name"] == "Test Task New"

    # Clean up
    client.delete("/api/v1/automation/tasks/test_task_new")


def test_create_task_invalid_id() -> None:
    """Test creating task with invalid ID."""
    response = client.post(
        "/api/v1/automation/tasks",
        json={
            "id": "invalid id!",  # Invalid characters
            "name": "Test",
            "description": "Test",
            "schedule_type": "interval",
            "schedule_value": "5m",
            "command": "echo test",
        },
    )
    assert response.status_code == 422


def test_duplicate_task_id() -> None:
    """Test creating task with duplicate ID."""
    # First create
    client.post(
        "/api/v1/automation/tasks",
        json={
            "id": "duplicate_test",
            "name": "Duplicate Test",
            "description": "Test",
            "schedule_type": "interval",
            "schedule_value": "5m",
            "command": "echo 'test'",
        },
    )

    # Try to create again
    response = client.post(
        "/api/v1/automation/tasks",
        json={
            "id": "duplicate_test",
            "name": "Duplicate Test 2",
            "description": "Test",
            "schedule_type": "interval",
            "schedule_value": "5m",
            "command": "echo 'test'",
        },
    )
    assert response.status_code == 400
    assert "already exists" in response.json()["error"]

    # Clean up
    client.delete("/api/v1/automation/tasks/duplicate_test")


def test_delete_task() -> None:
    """Test deleting a task."""
    # Create first
    client.post(
        "/api/v1/automation/tasks",
        json={
            "id": "task_to_delete",
            "name": "Task to Delete",
            "description": "Test",
            "schedule_type": "interval",
            "schedule_value": "5m",
            "command": "echo test",
        },
    )

    # Delete
    response = client.delete("/api/v1/automation/tasks/task_to_delete")
    assert response.status_code == 200
    assert "deleted" in response.json()["message"]

    # Verify deleted
    response = client.get("/api/v1/automation/tasks/task_to_delete")
    assert response.status_code == 404


# =============================================================================
# GitHub Actions Tests
# =============================================================================

def test_generate_github_actions_python_ci() -> None:
    """Test generating Python CI workflow."""
    response = client.post(
        "/api/v1/github-actions/generate",
        json={
            "workflow_type": "python-ci",
            "python_versions": ["3.10", "3.11"],
            "dependencies": ["requirements.txt"],
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["workflow_type"] == "python-ci"
    assert "content" in data
    assert "name: Python CI" in data["content"]
    assert "actions/checkout@v4" in data["content"]


def test_generate_github_actions_docker_ci() -> None:
    """Test generating Docker CI workflow."""
    response = client.post(
        "/api/v1/github-actions/generate",
        json={
            "workflow_type": "docker-ci",
            "image_name": "testapp",
            "registry": "ghcr.io",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["workflow_type"] == "docker-ci"
    assert "content" in data
    assert "actions/checkout@v4" in data["content"]
    assert "docker/build-push-action@v5" in data["content"]


def test_generate_github_actions_release() -> None:
    """Test generating Release workflow."""
    response = client.post(
        "/api/v1/github-actions/generate",
        json={
            "workflow_type": "release",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["workflow_type"] == "release"
    assert "content" in data
    # Check for either release action
    content = data["content"]
    assert "softprops/action-gh-release@v2" in content or "mikepenz/release-changelog-builder-action@v4" in content


def test_invalid_workflow_type() -> None:
    """Test generating invalid workflow type."""
    response = client.post(
        "/api/v1/github-actions/generate",
        json={
            "workflow_type": "invalid-type",
        },
    )
    # ValidationError is caught and converted to 400
    assert response.status_code == 400


# =============================================================================
# System Tests
# =============================================================================

def test_system_command() -> None:
    """Test running a system command."""
    response = client.post(
        "/api/v1/system/command",
        json={
            "command": "echo 'hello world'",
            "timeout": 10,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "success" in data
    assert data["success"] is True
    assert "hello world" in data["stdout"]


def test_system_health() -> None:
    """Test system health endpoint."""
    response = client.get("/api/v1/system/health")
    assert response.status_code == 200
    data = response.json()
    assert "disk_space" in data
    assert "memory" in data
    assert "cpu_load" in data
    assert "processes" in data


def test_backup_directory() -> None:
    """Test backup directory endpoint."""
    with patch("api.main.SystemAutomation.backup_directory") as mock_backup:
        mock_backup.return_value = True
        response = client.post(
            "/api/v1/system/backup",
            json={
                "source": "/tmp/source",
                "destination": "/tmp/dest",
            },
        )
        assert response.status_code == 200
        assert response.json()["message"] == "Backup created successfully"


def test_cleanup_old_files() -> None:
    """Test cleanup old files endpoint."""
    with patch("api.main.SystemAutomation.clean_old_files") as mock_cleanup:
        mock_cleanup.return_value = 5
        response = client.post(
            "/api/v1/system/cleanup",
            json={
                "directory": "/tmp/logs",
                "pattern": "*.log",
                "max_age_days": 30,
            },
        )
        assert response.status_code == 200
        assert response.json()["cleaned_files"] == 5


# =============================================================================
# Error Handling Tests
# =============================================================================

def test_404_handling() -> None:
    """Test 404 handling for unknown endpoints."""
    response = client.get("/api/v1/unknown/endpoint")
    assert response.status_code == 404


def test_validation_error_format() -> None:
    """Test validation error response format."""
    response = client.post(
        "/api/v1/automation/tasks",
        json={
            "id": "",  # Invalid: empty ID
            "name": "Test",
            "schedule_type": "interval",
            "schedule_value": "5m",
            "command": "echo test",
        },
    )
    # FastAPI returns validation errors with 422 and a detail field
    assert response.status_code == 422
    data = response.json()
    # Check for FastAPI's validation error format
    assert "detail" in data
    assert isinstance(data["detail"], list)


# =============================================================================
# Run Tests
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
