"""
Test suite for AI_pro API.
"""

import sys
import os
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Import test dependencies
try:
    import pytest
    from fastapi.testclient import TestClient
    from api.main import app
except ImportError as e:
    print(f"Test dependencies not available: {e}")
    print("Install with: pip install fastapi uvicorn pytest httpx")
    sys.exit(0)

client = TestClient(app)


def test_health_check():
    """Test health check endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "timestamp" in data
    assert "version" in data
    assert "uptime_seconds" in data
    assert "components" in data
    print("✓ Health check test passed")


def test_root_endpoint():
    """Test root endpoint."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "AI_pro API"
    assert "version" in data
    assert "endpoints" in data
    print("✓ Root endpoint test passed")


def test_list_tasks():
    """Test listing automation tasks."""
    response = client.get("/api/v1/automation/tasks")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    # Should have 3 sample tasks from config
    assert len(data) >= 3
    print(f"✓ List tasks test passed ({len(data)} tasks)")


def test_get_task():
    """Test getting a specific task."""
    response = client.get("/api/v1/automation/tasks/daily_backup")
    assert response.status_code == 200
    data = response.json()
    assert data["task_id"] == "daily_backup"
    assert data["name"] == "Daily Backup"
    print("✓ Get task test passed")


def test_get_nonexistent_task():
    """Test getting a non-existent task."""
    response = client.get("/api/v1/automation/tasks/nonexistent")
    assert response.status_code == 404
    print("✓ Non-existent task test passed")


def test_enable_disable_task():
    """Test enabling and disabling a task."""
    # Disable
    response = client.put("/api/v1/automation/tasks/daily_backup/disable")
    assert response.status_code == 200

    # Check status
    response = client.get("/api/v1/automation/tasks/daily_backup")
    assert response.status_code == 200
    data = response.json()
    assert data["enabled"] == False

    # Enable
    response = client.put("/api/v1/automation/tasks/daily_backup/enable")
    assert response.status_code == 200

    # Check status
    response = client.get("/api/v1/automation/tasks/daily_backup")
    assert response.status_code == 200
    data = response.json()
    assert data["enabled"] == True
    print("✓ Enable/disable task test passed")


def test_run_task():
    """Test running a task manually."""
    response = client.post("/api/v1/automation/tasks/hourly_health_check/run")
    assert response.status_code == 200
    data = response.json()
    assert "task_id" in data
    assert "status" in data
    assert data["status"] in ["completed", "failed"]
    print("✓ Run task test passed")


def test_get_task_history():
    """Test getting task history."""
    response = client.get("/api/v1/automation/tasks/hourly_health_check/history")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    print(f"✓ Task history test passed ({len(data)} executions)")


def test_generate_github_actions_python_ci():
    """Test generating Python CI workflow."""
    response = client.post(
        "/api/v1/github-actions/generate",
        json={
            "workflow_type": "python-ci",
            "python_versions": ["3.10", "3.11"],
            "dependencies": ["requirements.txt"]
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["workflow_type"] == "python-ci"
    assert "content" in data
    assert "name: Python CI" in data["content"]
    assert "actions/checkout@v4" in data["content"]
    print("✓ Python CI workflow generation test passed")


def test_generate_github_actions_docker_ci():
    """Test generating Docker CI workflow."""
    response = client.post(
        "/api/v1/github-actions/generate",
        json={
            "workflow_type": "docker-ci",
            "image_name": "testapp",
            "registry": "ghcr.io"
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["workflow_type"] == "docker-ci"
    assert "content" in data
    assert "actions/checkout@v4" in data["content"]
    assert "docker/build-push-action@v5" in data["content"]
    print("✓ Docker CI workflow generation test passed")


def test_generate_github_actions_release():
    """Test generating Release workflow."""
    response = client.post(
        "/api/v1/github-actions/generate",
        json={
            "workflow_type": "release"
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["workflow_type"] == "release"
    assert "content" in data
    assert "softprops/action-gh-release@v2" in data["content"]
    print("✓ Release workflow generation test passed")


def test_invalid_workflow_type():
    """Test generating invalid workflow type."""
    response = client.post(
        "/api/v1/github-actions/generate",
        json={
            "workflow_type": "invalid-type"
        }
    )
    assert response.status_code == 422  # Validation error
    print("✓ Invalid workflow type test passed")


def test_system_command():
    """Test running a system command."""
    response = client.post(
        "/api/v1/system/command",
        json={
            "command": "echo 'hello world'",
            "timeout": 10
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert "success" in data
    assert data["success"] == True
    assert "hello world" in data["stdout"]
    print("✓ System command test passed")


def test_system_health():
    """Test system health endpoint."""
    response = client.get("/api/v1/system/health")
    assert response.status_code == 200
    data = response.json()
    assert "disk_space" in data
    assert "memory" in data
    assert "cpu_load" in data
    assert "processes" in data
    print("✓ System health test passed")


def test_create_task():
    """Test creating a new task."""
    response = client.post(
        "/api/v1/automation/tasks",
        json={
            "id": "test_task",
            "name": "Test Task",
            "description": "A test task",
            "schedule_type": "interval",
            "schedule_value": "5m",
            "command": "echo 'test'",
            "enabled": True
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data["task_id"] == "test_task"
    assert data["name"] == "Test Task"
    assert data["enabled"] == True

    # Clean up
    client.delete("/api/v1/automation/tasks/test_task")
    print("✓ Create task test passed")


def test_duplicate_task_id():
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
            "command": "echo 'test'"
        }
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
            "command": "echo 'test'"
        }
    )
    assert response.status_code == 400
    assert "already exists" in response.json()["detail"]

    # Clean up
    client.delete("/api/v1/automation/tasks/duplicate_test")
    print("✓ Duplicate task ID test passed")


def run_all_tests():
    """Run all tests."""
    print("=" * 60)
    print("AI_pro API Test Suite")
    print("=" * 60)

    test_health_check()
    test_root_endpoint()
    test_list_tasks()
    test_get_task()
    test_get_nonexistent_task()
    test_enable_disable_task()
    test_run_task()
    test_get_task_history()
    test_generate_github_actions_python_ci()
    test_generate_github_actions_docker_ci()
    test_generate_github_actions_release()
    test_invalid_workflow_type()
    test_system_command()
    test_system_health()
    test_create_task()
    test_duplicate_task_id()

    print("\n" + "=" * 60)
    print("All API tests passed! ✓")
    print("=" * 60)


if __name__ == "__main__":
    run_all_tests()
