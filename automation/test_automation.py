"""
Test suite for Automation Module.
Comprehensive unit tests with pytest.
"""

import json
import os
import subprocess
import tempfile
from typing import Dict, List, Optional
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock, call

from automation.automation import (
    TaskScheduler,
    AutomationTask,
    TaskExecution,
    TaskStatus,
    GitHubActionsGenerator,
    SystemAutomation,
    create_sample_config,
)
from shared.exceptions import (
    ValidationError,
    TaskSchedulerError,
    SystemCommandError,
)


class TestAutomationTask:
    """Tests for AutomationTask dataclass."""

    def test_creation_with_required_fields(self) -> None:
        """Test creating task with required fields."""
        task = AutomationTask(
            id="test_task",
            name="Test Task",
            description="A test task",
            schedule_type="interval",
            schedule_value="1h",
            command="echo hello",
        )
        assert task.id == "test_task"
        assert task.name == "Test Task"
        assert task.enabled is True
        assert task.max_retries == 3
        assert task.environment == {}
        assert task.tags == []

    def test_creation_with_all_fields(self) -> None:
        """Test creating task with all fields."""
        task = AutomationTask(
            id="test_task",
            name="Test Task",
            description="A test task",
            schedule_type="daily",
            schedule_value="02:00",
            command="backup.sh",
            working_dir="/home/user",
            enabled=False,
            max_retries=5,
            retry_delay=120,
            timeout=7200,
            environment={"KEY": "value"},
            tags=["backup", "daily"],
        )
        assert task.working_dir == "/home/user"
        assert task.enabled is False
        assert task.max_retries == 5
        assert task.environment == {"KEY": "value"}
        assert task.tags == ["backup", "daily"]

    def test_validate_valid_task(self) -> None:
        """Test validation of valid task."""
        task = AutomationTask(
            id="valid",
            name="Valid Task",
            description="Test",
            schedule_type="interval",
            schedule_value="1h",
            command="echo test",
        )
        # Should not raise
        task.validate()

    def test_validate_empty_id(self) -> None:
        """Test validation fails for empty ID."""
        task = AutomationTask(
            id="",
            name="Test",
            description="Test",
            schedule_type="interval",
            schedule_value="1h",
            command="echo test",
        )
        with pytest.raises(ValidationError) as exc_info:
            task.validate()
        assert "Task ID cannot be empty" in str(exc_info.value)

    def test_validate_empty_name(self) -> None:
        """Test validation fails for empty name."""
        task = AutomationTask(
            id="test",
            name="",
            description="Test",
            schedule_type="interval",
            schedule_value="1h",
            command="echo test",
        )
        with pytest.raises(ValidationError) as exc_info:
            task.validate()
        assert "Task name cannot be empty" in str(exc_info.value)

    def test_validate_invalid_schedule_type(self) -> None:
        """Test validation fails for invalid schedule type."""
        task = AutomationTask(
            id="test",
            name="Test",
            description="Test",
            schedule_type="invalid",
            schedule_value="1h",
            command="echo test",
        )
        with pytest.raises(ValidationError) as exc_info:
            task.validate()
        assert "Invalid schedule_type" in str(exc_info.value)

    def test_validate_empty_command(self) -> None:
        """Test validation fails for empty command."""
        task = AutomationTask(
            id="test",
            name="Test",
            description="Test",
            schedule_type="interval",
            schedule_value="1h",
            command="",
        )
        with pytest.raises(ValidationError) as exc_info:
            task.validate()
        assert "Command cannot be empty" in str(exc_info.value)

    def test_validate_negative_max_retries(self) -> None:
        """Test validation fails for negative max_retries."""
        task = AutomationTask(
            id="test",
            name="Test",
            description="Test",
            schedule_type="interval",
            schedule_value="1h",
            command="echo test",
            max_retries=-1,
        )
        with pytest.raises(ValidationError) as exc_info:
            task.validate()
        assert "max_retries cannot be negative" in str(exc_info.value)

    def test_validate_negative_retry_delay(self) -> None:
        """Test validation fails for negative retry_delay."""
        task = AutomationTask(
            id="test",
            name="Test",
            description="Test",
            schedule_type="interval",
            schedule_value="1h",
            command="echo test",
            retry_delay=-1,
        )
        with pytest.raises(ValidationError) as exc_info:
            task.validate()
        assert "retry_delay cannot be negative" in str(exc_info.value)

    def test_validate_zero_timeout(self) -> None:
        """Test validation fails for zero timeout."""
        task = AutomationTask(
            id="test",
            name="Test",
            description="Test",
            schedule_type="interval",
            schedule_value="1h",
            command="echo test",
            timeout=0,
        )
        with pytest.raises(ValidationError) as exc_info:
            task.validate()
        assert "timeout must be positive" in str(exc_info.value)

    @pytest.mark.parametrize("schedule_type,value,valid", [
        ("interval", "1h", True),
        ("interval", "30m", True),
        ("interval", "5s", True),
        ("interval", "invalid", False),
        ("daily", "02:00", True),
        ("daily", "25:00", False),
        ("daily", "13:30", True),
        ("weekly", "monday", True),
        ("weekly", "Friday", True),
        ("weekly", "funday", False),
        ("monthly", "1", True),
        ("monthly", "31", True),
        ("monthly", "0", False),
        ("monthly", "32", False),
        ("cron", "0 2 * * *", True),
        ("cron", "0 2 * *", False),
    ])
    def test_validate_schedule_value(self, schedule_type: str, value: str, valid: bool) -> None:
        """Test schedule value validation for different types."""
        task = AutomationTask(
            id="test",
            name="Test",
            description="Test",
            schedule_type=schedule_type,
            schedule_value=value,
            command="echo test",
        )
        if valid:
            task.validate()
        else:
            with pytest.raises(ValidationError):
                task.validate()


class TestTaskExecution:
    """Tests for TaskExecution dataclass."""

    def test_creation(self) -> None:
        """Test creating execution record."""
        execution = TaskExecution(
            task_id="test",
            task_name="Test Task",
            status=TaskStatus.RUNNING,
            start_time="2024-01-01T00:00:00",
        )
        assert execution.task_id == "test"
        assert execution.status == TaskStatus.RUNNING
        assert execution.retry_count == 0

    def test_to_dict(self) -> None:
        """Test conversion to dictionary."""
        execution = TaskExecution(
            task_id="test",
            task_name="Test Task",
            status=TaskStatus.COMPLETED,
            start_time="2024-01-01T00:00:00",
            end_time="2024-01-01T00:01:00",
            duration=60.0,
            output="Success",
            error="",
            retry_count=1,
        )
        data = execution.to_dict()
        assert data["task_id"] == "test"
        assert data["status"] == "completed"
        assert data["duration"] == 60.0
        assert data["retry_count"] == 1


class TestTaskScheduler:
    """Tests for TaskScheduler class."""

    @pytest.fixture
    def temp_config(self) -> Path:
        """Create a temporary config file."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
            config = create_sample_config()
            json.dump(config, f)
            temp_path = Path(f.name)
        yield temp_path
        if temp_path.exists():
            temp_path.unlink()

    @pytest.fixture
    def scheduler(self, temp_config: Path) -> TaskScheduler:
        """Create a TaskScheduler instance."""
        return TaskScheduler(str(temp_config))

    def test_load_config(self, scheduler: TaskScheduler) -> None:
        """Test loading configuration."""
        assert len(scheduler.tasks) == 3
        assert "daily_backup" in scheduler.tasks
        assert "weekly_cleanup" in scheduler.tasks
        assert "hourly_health_check" in scheduler.tasks

    def test_add_task(self, scheduler: TaskScheduler) -> None:
        """Test adding a new task."""
        task = AutomationTask(
            id="new_task",
            name="New Task",
            description="A new task",
            schedule_type="interval",
            schedule_value="5m",
            command="echo test",
        )
        scheduler.add_task(task)

        assert "new_task" in scheduler.tasks
        assert scheduler.tasks["new_task"].name == "New Task"

    def test_add_duplicate_task(self, scheduler: TaskScheduler) -> None:
        """Test adding duplicate task raises error."""
        task = AutomationTask(
            id="daily_backup",
            name="Duplicate",
            description="Test",
            schedule_type="interval",
            schedule_value="1h",
            command="echo test",
        )
        with pytest.raises(TaskSchedulerError) as exc_info:
            scheduler.add_task(task)
        assert "already exists" in str(exc_info.value)

    def test_remove_task(self, scheduler: TaskScheduler) -> None:
        """Test removing a task."""
        scheduler.remove_task("daily_backup")
        assert "daily_backup" not in scheduler.tasks

    def test_remove_nonexistent_task(self, scheduler: TaskScheduler) -> None:
        """Test removing nonexistent task raises error."""
        with pytest.raises(TaskSchedulerError) as exc_info:
            scheduler.remove_task("nonexistent")
        assert "not found" in str(exc_info.value)

    def test_enable_disable_task(self, scheduler: TaskScheduler) -> None:
        """Test enabling and disabling a task."""
        # Disable
        scheduler.enable_task("daily_backup", False)
        assert scheduler.tasks["daily_backup"].enabled is False

        # Enable
        scheduler.enable_task("daily_backup", True)
        assert scheduler.tasks["daily_backup"].enabled is True

    def test_enable_nonexistent_task(self, scheduler: TaskScheduler) -> None:
        """Test enabling nonexistent task raises error."""
        with pytest.raises(TaskSchedulerError):
            scheduler.enable_task("nonexistent", True)

    @patch("automation.automation.schedule")
    def test_schedule_interval(self, mock_schedule: MagicMock, scheduler: TaskScheduler) -> None:
        """Test scheduling interval task."""
        # Enable the task first (it's disabled in config)
        scheduler.enable_task("hourly_health_check", True)
        task = scheduler.tasks["hourly_health_check"]
        scheduler._schedule_task(task)

        # Verify schedule.every was called
        assert mock_schedule.every.called

    @patch("automation.automation.schedule")
    def test_schedule_daily(self, mock_schedule: MagicMock, scheduler: TaskScheduler) -> None:
        """Test scheduling daily task."""
        # Enable the task first (it's disabled in config)
        scheduler.enable_task("daily_backup", True)
        task = scheduler.tasks["daily_backup"]
        scheduler._schedule_task(task)

        # Verify schedule.every().day.at was called
        mock_schedule.every().day.at.assert_called_once()

    @patch("automation.automation.schedule")
    def test_schedule_weekly(self, mock_schedule: MagicMock, scheduler: TaskScheduler) -> None:
        """Test scheduling weekly task."""
        # Enable the task first (it's disabled in config)
        scheduler.enable_task("weekly_cleanup", True)
        task = scheduler.tasks["weekly_cleanup"]
        # Just verify it doesn't crash
        scheduler._schedule_task(task)
        assert mock_schedule.every.called

    def test_matches_cron(self, scheduler: TaskScheduler) -> None:
        """Test cron matching."""
        # This is hard to test without mocking datetime
        # Just verify it doesn't crash
        result = scheduler._matches_cron("* * * * *")
        assert isinstance(result, bool)

    def test_get_execution_history(self, scheduler: TaskScheduler) -> None:
        """Test getting execution history."""
        # Add some mock executions
        scheduler.execution_history = [
            TaskExecution(
                task_id="test",
                task_name="Test",
                status=TaskStatus.COMPLETED,
                start_time="2024-01-01T00:00:00",
            ),
            TaskExecution(
                task_id="test",
                task_name="Test",
                status=TaskStatus.FAILED,
                start_time="2024-01-01T01:00:00",
            ),
        ]

        history = scheduler.get_execution_history("test", limit=10)
        assert len(history) == 2

        # Test filtering by task_id
        history = scheduler.get_execution_history("other", limit=10)
        assert len(history) == 0

    def test_get_task_status(self, scheduler: TaskScheduler) -> None:
        """Test getting task status."""
        status = scheduler.get_task_status("daily_backup")
        assert "task" in status
        assert "last_execution" in status
        assert "next_run" in status

    def test_get_task_status_not_found(self, scheduler: TaskScheduler) -> None:
        """Test getting status of nonexistent task."""
        with pytest.raises(TaskSchedulerError):
            scheduler.get_task_status("nonexistent")

    def test_start_stop(self, scheduler: TaskScheduler) -> None:
        """Test starting and stopping scheduler."""
        scheduler.start()
        assert scheduler.running is True
        scheduler.stop()
        assert scheduler.running is False


class TestGitHubActionsGenerator:
    """Tests for GitHubActionsGenerator class."""

    def test_generate_python_ci(self) -> None:
        """Test generating Python CI workflow."""
        workflow = GitHubActionsGenerator.generate_python_ci()

        assert "name: Python CI" in workflow
        assert "actions/checkout@v4" in workflow
        assert "actions/setup-python@v5" in workflow
        assert "pytest" in workflow
        assert "ruff check" in workflow
        assert "mypy" in workflow

    def test_generate_python_ci_custom(self) -> None:
        """Test generating Python CI with custom parameters."""
        workflow = GitHubActionsGenerator.generate_python_ci(
            python_versions=["3.10", "3.11"],
            test_command="pytest -v",
            lint_command="flake8",
            publish=True,
        )

        assert "3.10" in workflow
        assert "3.11" in workflow
        assert "pytest -v" in workflow
        assert "flake8" in workflow
        assert "pypa/gh-action-pypi-publish" in workflow

    def test_generate_docker_ci(self) -> None:
        """Test generating Docker CI workflow."""
        workflow = GitHubActionsGenerator.generate_docker_ci()

        assert "name: Docker CI" in workflow
        assert "docker/setup-buildx-action@v3" in workflow
        assert "docker/build-push-action@v5" in workflow
        assert "ghcr.io" in workflow

    def test_generate_docker_ci_custom(self) -> None:
        """Test generating Docker CI with custom parameters."""
        workflow = GitHubActionsGenerator.generate_docker_ci(
            image_name="custom-app",
            registry="docker.io",
            platforms=["linux/amd64"],
        )

        assert "custom-app" in workflow
        assert "docker.io" in workflow
        assert "linux/amd64" in workflow

    def test_generate_release_workflow(self) -> None:
        """Test generating release workflow."""
        workflow = GitHubActionsGenerator.generate_release_workflow()

        assert "name: Release" in workflow
        softprops_check = "softprops/action-gh-release@v2" in workflow
        mikepenz_check = "mikepenz/release-changelog-builder-action@v4" in workflow
        assert softprops_check or mikepenz_check


class TestSystemAutomation:
    """Tests for SystemAutomation class."""

    def test_run_command_success(self) -> None:
        """Test successful command execution."""
        result = SystemAutomation.run_command("echo hello")
        assert result["success"] is True
        assert result["returncode"] == 0
        assert "hello" in result["stdout"]

    def test_run_command_failure(self) -> None:
        """Test failed command execution."""
        result = SystemAutomation.run_command("false")
        assert result["success"] is False
        assert result["returncode"] != 0

    def test_run_command_timeout(self) -> None:
        """Test command timeout."""
        result = SystemAutomation.run_command("sleep 10", timeout=1)
        assert result["success"] is False
        assert result["returncode"] == -1
        assert "timed out" in result["stderr"]

    def test_run_command_with_env(self) -> None:
        """Test command with custom environment."""
        # Use a command that prints the environment variable directly
        # Since we don't use shell=True, we need a different approach
        result = SystemAutomation.run_command(
            "python -c \"import os; print(os.environ.get('TEST_VAR', ''))\"",
            env={"TEST_VAR": "custom_value"},
        )
        assert result["success"] is True
        assert "custom_value" in result["stdout"]

    def test_run_command_with_cwd(self) -> None:
        """Test command with custom working directory."""
        with tempfile.TemporaryDirectory() as tmpdir:
            result = SystemAutomation.run_command("pwd", cwd=tmpdir)
            assert result["success"] is True
            # Normalize paths for comparison
            assert os.path.realpath(tmpdir) in os.path.realpath(result["stdout"].strip())

    def test_health_check(self) -> None:
        """Test health check."""
        checks = SystemAutomation.health_check()
        assert "disk_space" in checks
        assert "memory" in checks
        assert "cpu_load" in checks
        assert "processes" in checks

    @patch("shutil.copytree")
    def test_backup_directory_success(self, mock_copytree: MagicMock) -> None:
        """Test successful backup."""
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as dst:
            src_path = Path(src) / "test_dir"
            src_path.mkdir()

            # Create a file in source
            (src_path / "file.txt").write_text("content")

            success = SystemAutomation.backup_directory(src, dst)
            assert success is True

    def test_backup_directory_nonexistent_source(self) -> None:
        """Test backup with nonexistent source."""
        with pytest.raises(SystemCommandError) as exc_info:
            SystemAutomation.backup_directory("/nonexistent", "/tmp")
        assert "does not exist" in str(exc_info.value)

    def test_clean_old_files(self) -> None:
        """Test cleaning old files."""
        with tempfile.TemporaryDirectory() as tmpdir:
            dir_path = Path(tmpdir)

            # Create old file
            old_file = dir_path / "old.log"
            old_file.write_text("old")

            # Create new file
            new_file = dir_path / "new.log"
            new_file.write_text("new")

            # Mock the modification time of old file
            import os
            from datetime import datetime, timedelta
            old_time = (datetime.now() - timedelta(days=40)).timestamp()
            os.utime(old_file, (old_time, old_time))

            cleaned = SystemAutomation.clean_old_files(tmpdir, "*.log", max_age_days=30)
            assert cleaned == 1
            assert not old_file.exists()
            assert new_file.exists()


class TestCreateSampleConfig:
    """Tests for create_sample_config function."""

    def test_create_sample_config(self) -> None:
        """Test creating sample configuration."""
        config = create_sample_config()

        assert "tasks" in config
        assert len(config["tasks"]) == 3

        task_ids = {t["id"] for t in config["tasks"]}
        assert "daily_backup" in task_ids
        assert "weekly_cleanup" in task_ids
        assert "hourly_health_check" in task_ids


class TestSchedulerRetry:
    """Tests for scheduler retry logic."""

    def test_task_fails_after_exact_max_retries(self) -> None:
        """Test that a task fails after exactly max_retries attempts."""
        scheduler = TaskScheduler()
        task = AutomationTask(
            id="retry_test",
            name="Retry Test",
            description="Test retry behavior",
            schedule_type="interval",
            schedule_value="1m",
            command="fake_command",
            max_retries=3,
            retry_delay=0.01,  # Very short delay for testing
        )
        scheduler.tasks["retry_test"] = task

        # Execute the task - it should fail and retry 3 times
        # Mock _run_command_safe to always fail
        original_run = scheduler._run_command_safe
        scheduler._run_command_safe = lambda cmd, cwd, env, timeout: subprocess.CompletedProcess(
            args=cmd, returncode=1, stdout=b"", stderr=b"command failed"
        )

        scheduler._execute_task("retry_test")

        # Find the execution record
        execution = None
        for exec_record in scheduler.execution_history:
            if exec_record.task_id == "retry_test":
                execution = exec_record
                break

        assert execution is not None
        # Should have attempted max_retries (3) times
        assert execution.retry_count == 3, f"Expected retry_count=3, got {execution.retry_count}"
        # Should be permanently failed after exhausting retries
        assert execution.status == TaskStatus.FAILED
        assert "after 3 retry attempts" in execution.error

    def test_task_succeeds_on_second_attempt(self) -> None:
        """Test that a task can succeed after one retry."""
        scheduler = TaskScheduler()
        execution_tracker: List[Optional[TaskExecution]] = []

        task = AutomationTask(
            id="retry_success",
            name="Retry Success",
            description="Test retry then success",
            schedule_type="interval",
            schedule_value="1m",
            command="echo 'success'",  # This will succeed
            max_retries=3,
            retry_delay=0.01,
        )
        scheduler.tasks["retry_success"] = task

        # Mock _run_command_safe to fail first, then succeed
        call_count = {"value": 0}

        def mock_run_command(cmd, cwd, env, timeout):
            call_count["value"] += 1
            if call_count["value"] == 1:
                # First call fails
                return subprocess.CompletedProcess(
                    args=cmd, returncode=1, stdout=b"", stderr=b"failed"
                )
            else:
                # Second call succeeds
                return subprocess.CompletedProcess(
                    args=cmd, returncode=0, stdout=b"success\n", stderr=b""
                )

        original_run = scheduler._run_command_safe
        scheduler._run_command_safe = mock_run_command

        scheduler._execute_task("retry_success")

        # Find the execution record
        execution = None
        for exec_record in scheduler.execution_history:
            if exec_record.task_id == "retry_success":
                execution = exec_record
                break

        assert execution is not None
        # Should have retried once (retry_count = 1)
        assert execution.retry_count == 1, f"Expected retry_count=1, got {execution.retry_count}"
        # Should eventually succeed
        assert execution.status == TaskStatus.COMPLETED


# Allow running tests directly
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
