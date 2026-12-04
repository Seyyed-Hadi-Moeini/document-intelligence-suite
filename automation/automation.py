"""
Professional Automation Module
Provides scheduling, GitHub Actions workflow generation, and task automation capabilities.

Features:
- Task scheduling with multiple schedule types (interval, daily, weekly, monthly, cron)
- Retry logic with configurable attempts and exponential backoff
- Execution history tracking with detailed status
- GitHub Actions workflow generation (Python CI, Docker CI, Release)
- System utilities (backup, cleanup, health checks, command execution)
"""

import json
import logging
import os
import shlex
import shutil
import subprocess
import threading
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Union

import schedule

from shared.config import get_settings
from shared.exceptions import (
    ConfigurationError,
    SystemCommandError,
    TaskExecutionError,
    TaskSchedulerError,
    ValidationError,
    WorkflowGenerationError,
)
from shared.logging import get_logger, LoggerMixin


logger = get_logger(__name__)


class TaskStatus(Enum):
    """Task execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class AutomationTask:
    """
    Represents an automated task.

    Attributes:
        id: Unique task identifier
        name: Human-readable task name
        description: Task description
        schedule_type: Schedule type ('interval', 'daily', 'weekly', 'monthly', 'cron')
        schedule_value: Schedule value (e.g., '1h', '09:00', 'monday', '1 0 * * *')
        command: Command to execute
        working_dir: Working directory for command execution
        enabled: Whether task is enabled
        max_retries: Maximum retry attempts
        retry_delay: Delay between retries in seconds
        timeout: Command timeout in seconds
        environment: Environment variables
        tags: Task tags for categorization
    """
    id: str
    name: str
    description: str
    schedule_type: str
    schedule_value: str
    command: str
    working_dir: str = "."
    enabled: bool = True
    max_retries: int = 3
    retry_delay: int = 60
    timeout: int = 3600
    environment: Dict[str, str] = None
    tags: List[str] = None

    def __post_init__(self) -> None:
        if self.environment is None:
            self.environment = {}
        if self.tags is None:
            self.tags = []

    def validate(self) -> None:
        """Validate task configuration."""
        if not self.id or not self.id.strip():
            raise ValidationError("Task ID cannot be empty", field="id")

        if not self.name or not self.name.strip():
            raise ValidationError("Task name cannot be empty", field="name")

        valid_schedule_types = ("interval", "daily", "weekly", "monthly", "cron")
        if self.schedule_type not in valid_schedule_types:
            raise ValidationError(
                f"Invalid schedule_type: {self.schedule_type}. "
                f"Must be one of: {', '.join(valid_schedule_types)}",
                field="schedule_type",
                value=self.schedule_type,
            )

        if not self.command or not self.command.strip():
            raise ValidationError("Command cannot be empty", field="command")

        if self.max_retries < 0:
            raise ValidationError("max_retries cannot be negative", field="max_retries")

        if self.retry_delay < 0:
            raise ValidationError("retry_delay cannot be negative", field="retry_delay")

        if self.timeout <= 0:
            raise ValidationError("timeout must be positive", field="timeout")

        # Validate schedule_value based on schedule_type
        self._validate_schedule_value()

    def _validate_schedule_value(self) -> None:
        """Validate schedule_value format based on schedule_type."""
        if self.schedule_type == "interval":
            # Should be like '1h', '30m', '5s'
            import re
            if not re.match(r"^\d+[hms]$", self.schedule_value):
                raise ValidationError(
                    "Interval schedule_value must be like '1h', '30m', or '5s'",
                    field="schedule_value",
                    value=self.schedule_value,
                )

        elif self.schedule_type == "daily":
            # Should be HH:MM in 24-hour format
            import re
            if not re.match(r"^([01]?\d|2[0-3]):([0-5]\d)$", self.schedule_value):
                raise ValidationError(
                    "Daily schedule_value must be HH:MM in 24-hour format (e.g., '02:00')",
                    field="schedule_value",
                    value=self.schedule_value,
                )

        elif self.schedule_type == "weekly":
            # Should be a day name
            valid_days = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
            if self.schedule_value.lower() not in valid_days:
                raise ValidationError(
                    f"Weekly schedule_value must be a day name: {', '.join(valid_days)}",
                    field="schedule_value",
                    value=self.schedule_value,
                )

        elif self.schedule_type == "monthly":
            # Should be a day number 1-31
            try:
                day = int(self.schedule_value)
                if not 1 <= day <= 31:
                    raise ValueError
            except ValueError:
                raise ValidationError(
                    "Monthly schedule_value must be a day number 1-31",
                    field="schedule_value",
                    value=self.schedule_value,
                )

        elif self.schedule_type == "cron":
            # Basic cron validation (5 fields)
            parts = self.schedule_value.split()
            if len(parts) != 5:
                raise ValidationError(
                    "Cron schedule_value must have 5 fields (minute hour day month weekday)",
                    field="schedule_value",
                    value=self.schedule_value,
                )


@dataclass
class TaskExecution:
    """Record of a task execution."""
    task_id: str
    task_name: str
    status: TaskStatus
    start_time: str
    end_time: Optional[str] = None
    duration: Optional[float] = None
    output: str = ""
    error: str = ""
    retry_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "task_id": self.task_id,
            "task_name": self.task_name,
            "status": self.status.value,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration": self.duration,
            "output": self.output,
            "error": self.error,
            "retry_count": self.retry_count,
        }


class TaskScheduler(LoggerMixin):
    """
    Professional task scheduler with support for multiple schedule types,
    retry logic, and execution tracking.

    Features:
    - Multiple schedule types: interval, daily, weekly, monthly, cron
    - Configurable retry logic with exponential backoff
    - Execution history with detailed status
    - Thread-safe operations
    - Graceful shutdown
    """

    def __init__(self, config_path: Union[str, Path] = "automation_config.json") -> None:
        """
        Initialize TaskScheduler.

        Args:
            config_path: Path to configuration file
        """
        self.config_path = Path(config_path)
        self.tasks: Dict[str, AutomationTask] = {}
        self.execution_history: List[TaskExecution] = []
        self.running = False
        self.scheduler_thread: Optional[threading.Thread] = None
        self._lock = threading.RLock()
        self._load_config()

    def _load_config(self) -> None:
        """Load tasks from configuration file."""
        if not self.config_path.exists():
            self.logger.info("Config file not found: %s", self.config_path)
            return

        try:
            with open(self.config_path, "r", encoding="utf-8") as f:
                data = json.load(f)

            for task_data in data.get("tasks", []):
                task = AutomationTask(**task_data)
                task.validate()
                self.tasks[task.id] = task

            self.logger.info("Loaded %d tasks from %s", len(self.tasks), self.config_path)
        except json.JSONDecodeError as e:
            raise ConfigurationError(
                f"Invalid JSON in config file: {self.config_path}",
                config_file=str(self.config_path),
                cause=e,
            ) from e
        except Exception as e:
            raise ConfigurationError(
                f"Failed to load config: {self.config_path}",
                config_file=str(self.config_path),
                cause=e,
            ) from e

    def save_config(self) -> None:
        """Save tasks to configuration file."""
        data = {
            "tasks": [asdict(task) for task in self.tasks.values()],
            "updated": datetime.now().isoformat(),
        }
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.config_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        self.logger.info("Saved %d tasks to %s", len(self.tasks), self.config_path)

    def add_task(self, task: AutomationTask) -> None:
        """
        Add a new automation task.

        Args:
            task: AutomationTask to add

        Raises:
            ValidationError: If task validation fails
            TaskSchedulerError: If task ID already exists
        """
        task.validate()

        with self._lock:
            if task.id in self.tasks:
                raise TaskSchedulerError(
                    f"Task with ID '{task.id}' already exists",
                    task_id=task.id,
                )

            self.tasks[task.id] = task
            self.save_config()

            if self.running:
                self._schedule_task(task)

        self.logger.info("Added task: %s (%s)", task.name, task.id)

    def remove_task(self, task_id: str) -> None:
        """
        Remove a task.

        Args:
            task_id: Task ID to remove

        Raises:
            TaskSchedulerError: If task not found
        """
        with self._lock:
            if task_id not in self.tasks:
                raise TaskSchedulerError(
                    f"Task not found: {task_id}",
                    task_id=task_id,
                )

            del self.tasks[task_id]
            self.save_config()
            schedule.clear(task_id)

        self.logger.info("Removed task: %s", task_id)

    def enable_task(self, task_id: str, enabled: bool = True) -> None:
        """
        Enable or disable a task.

        Args:
            task_id: Task ID
            enabled: Whether to enable (True) or disable (False)

        Raises:
            TaskSchedulerError: If task not found
        """
        with self._lock:
            if task_id not in self.tasks:
                raise TaskSchedulerError(
                    f"Task not found: {task_id}",
                    task_id=task_id,
                )

            self.tasks[task_id].enabled = enabled
            self.save_config()

            if not enabled:
                schedule.clear(task_id)
            elif self.running:
                self._schedule_task(self.tasks[task_id])

        self.logger.info("Task %s %s", task_id, "enabled" if enabled else "disabled")

    def _schedule_task(self, task: AutomationTask) -> None:
        """Schedule a task based on its configuration."""
        if not task.enabled:
            return

        try:
            job = None

            if task.schedule_type == "interval":
                job = self._schedule_interval(task)

            elif task.schedule_type == "daily":
                job = schedule.every().day.at(task.schedule_value)

            elif task.schedule_type == "weekly":
                day = task.schedule_value.lower()
                job = getattr(schedule.every(), day)

            elif task.schedule_type == "monthly":
                # Schedule daily and filter by day in execution
                job = schedule.every().day.at("00:00")

            elif task.schedule_type == "cron":
                # Check every minute for cron match
                job = schedule.every().minute

            if job:
                job.do(self._execute_task, task.id).tag(task.id)
                self.logger.debug("Scheduled task %s: %s", task.id, task.schedule_type)

        except Exception as e:
            self.logger.exception("Failed to schedule task %s", task.id)
            raise TaskSchedulerError(
                f"Failed to schedule task {task.id}",
                task_id=task.id,
                cause=e,
            ) from e

    def _schedule_interval(self, task: AutomationTask) -> schedule.Job:
        """Schedule interval-based task."""
        value = task.schedule_value
        if value.endswith("h"):
            return schedule.every(int(value[:-1])).hours
        elif value.endswith("m"):
            return schedule.every(int(value[:-1])).minutes
        elif value.endswith("s"):
            return schedule.every(int(value[:-1])).seconds
        else:
            # Default to minutes
            return schedule.every(int(value)).minutes

    def _execute_task(self, task_id: str) -> None:
        """Execute a scheduled task with retry support."""
        with self._lock:
            if task_id not in self.tasks:
                self.logger.warning("Task %s not found, skipping execution", task_id)
                return

            task = self.tasks[task_id]

        # Check monthly schedule
        if task.schedule_type == "monthly":
            day = int(task.schedule_value)
            if datetime.now().day != day:
                return

        # Check cron schedule
        if task.schedule_type == "cron":
            if not self._matches_cron(task.schedule_value):
                return

        execution = TaskExecution(
            task_id=task.id,
            task_name=task.name,
            status=TaskStatus.RUNNING,
            start_time=datetime.now().isoformat(),
        )

        with self._lock:
            self.execution_history.append(execution)

        while True:
            self.logger.info("Executing task: %s (attempt %d/%d)", task.name, execution.retry_count + 1, task.max_retries + 1)
            try:
                # Prepare environment
                env = os.environ.copy()
                env.update(task.environment)

                # Execute command WITHOUT shell=True for security
                result = self._run_command_safe(
                    task.command,
                    cwd=task.working_dir,
                    env=env,
                    timeout=task.timeout,
                )

                execution.end_time = datetime.now().isoformat()
                execution.duration = (
                    datetime.fromisoformat(execution.end_time) -
                    datetime.fromisoformat(execution.start_time)
                ).total_seconds()
                execution.output = result.stdout if isinstance(result.stdout, str) else (result.stdout.decode("utf-8", errors="replace") if result.stdout else "")
                execution.error = result.stderr if isinstance(result.stderr, str) else (result.stderr.decode("utf-8", errors="replace") if result.stderr else "")

                if result.returncode == 0:
                    execution.status = TaskStatus.COMPLETED
                    self.logger.info("Task completed: %s", task.name)
                    break
                else:
                    execution.status = TaskStatus.FAILED
                    self.logger.error("Task failed: %s - %s", task.name, execution.error)

            except subprocess.TimeoutExpired:
                execution.end_time = datetime.now().isoformat()
                execution.status = TaskStatus.FAILED
                execution.error = f"Task timed out after {task.timeout} seconds"
                self.logger.error("Task timeout: %s", task.name)

            except Exception as e:
                execution.end_time = datetime.now().isoformat()
                execution.status = TaskStatus.FAILED
                execution.error = str(e)
                self.logger.exception("Task error: %s", task.name)

            # Handle retries - increment retry_count on the existing execution
            # and respect max_retries to prevent infinite retries
            if execution.status == TaskStatus.FAILED and execution.retry_count < task.max_retries:
                execution.retry_count += 1
                delay = task.retry_delay * (2 ** (execution.retry_count - 1))  # Exponential backoff
                self.logger.info(
                    "Retrying task %s (attempt %d/%d) after %fs",
                    task.name, execution.retry_count, task.max_retries, delay
                )
                time.sleep(delay)
                execution.status = TaskStatus.RUNNING
            else:
                if execution.status == TaskStatus.FAILED and execution.retry_count >= task.max_retries:
                    execution.error = f"Task failed after {task.max_retries} retry attempts: {execution.error}"
                break

    def _run_command_safe(
        self,
        command: str,
        cwd: str,
        env: Dict[str, str],
        timeout: int,
    ) -> subprocess.CompletedProcess:
        """
        Run command safely without shell=True.

        Args:
            command: Command string
            cwd: Working directory
            env: Environment variables
            timeout: Timeout in seconds

        Returns:
            CompletedProcess result
        """
        # Split command into arguments safely
        args = shlex.split(command, posix=os.name == "posix")

        return subprocess.run(
            args,
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )

    def _matches_cron(self, cron_expr: str) -> bool:
        """
        Check if current time matches cron expression.

        Args:
            cron_expr: Cron expression (5 fields: minute hour day month weekday)

        Returns:
            True if matches, False otherwise
        """
        parts = cron_expr.split()
        if len(parts) != 5:
            return False

        now = datetime.now()
        minute, hour, day, month, weekday = parts

        def match(field: str, value: int, max_val: int) -> bool:
            if field == "*":
                return True
            if "/" in field:
                base, step = field.split("/")
                if base == "*":
                    return value % int(step) == 0
            if "," in field:
                return value in [int(x) for x in field.split(",")]
            if "-" in field:
                start, end = field.split("-")
                return int(start) <= value <= int(end)
            try:
                return value == int(field)
            except ValueError:
                return False

        return (
            match(minute, now.minute, 59) and
            match(hour, now.hour, 23) and
            match(day, now.day, 31) and
            match(month, now.month, 12) and
            match(weekday, now.weekday(), 6)
        )

    def start(self) -> None:
        """Start the scheduler."""
        with self._lock:
            if self.running:
                return

            self.running = True
            for task in self.tasks.values():
                self._schedule_task(task)

            self.scheduler_thread = threading.Thread(
                target=self._run_scheduler,
                daemon=True,
                name="TaskScheduler",
            )
            self.scheduler_thread.start()

        self.logger.info("Scheduler started with %d tasks", len(self.tasks))

    def _run_scheduler(self) -> None:
        """Run the scheduler loop."""
        while self.running:
            try:
                schedule.run_pending()
            except Exception as e:
                self.logger.exception("Scheduler error")
            time.sleep(1)

    def stop(self) -> None:
        """Stop the scheduler."""
        with self._lock:
            self.running = False

        if self.scheduler_thread:
            self.scheduler_thread.join(timeout=5)

        schedule.clear()
        self.logger.info("Scheduler stopped")

    def run_task_now(self, task_id: str) -> TaskExecution:
        """
        Manually trigger a task execution.

        Args:
            task_id: Task ID to execute

        Returns:
            TaskExecution record

        Raises:
            TaskSchedulerError: If task not found
        """
        with self._lock:
            if task_id not in self.tasks:
                raise TaskSchedulerError(
                    f"Task not found: {task_id}",
                    task_id=task_id,
                )

        self._execute_task(task_id)

        with self._lock:
            return self.execution_history[-1]

    def get_execution_history(
        self,
        task_id: Optional[str] = None,
        limit: int = 50,
    ) -> List[TaskExecution]:
        """
        Get execution history.

        Args:
            task_id: Optional task ID to filter by
            limit: Maximum number of records to return

        Returns:
            List of TaskExecution records
        """
        with self._lock:
            history = self.execution_history

        if task_id:
            history = [e for e in history if e.task_id == task_id]

        return history[-limit:]

    def get_task_status(self, task_id: str) -> Dict[str, Any]:
        """
        Get current status of a task.

        Args:
            task_id: Task ID

        Returns:
            Status dictionary

        Raises:
            TaskSchedulerError: If task not found
        """
        with self._lock:
            if task_id not in self.tasks:
                raise TaskSchedulerError(
                    f"Task not found: {task_id}",
                    task_id=task_id,
                )

            task = self.tasks[task_id]
            recent = self.get_execution_history(task_id, limit=1)

        return {
            "task": asdict(task),
            "last_execution": recent[0].to_dict() if recent else None,
            "next_run": self._get_next_run(task),
        }

    def _get_next_run(self, task: AutomationTask) -> Optional[str]:
        """Get next scheduled run time (approximate)."""
        if not task.enabled:
            return None

        jobs = schedule.get_jobs(task.id)
        if jobs:
            next_run = jobs[0].next_run
            if next_run:
                return next_run.isoformat()
        return None


class GitHubActionsGenerator(LoggerMixin):
    """
    Generate professional GitHub Actions workflows for CI/CD pipelines.

    Supported workflow types:
    - Python CI: Multi-version testing, linting, type checking, coverage
    - Docker CI: Multi-platform builds, registry push, security scanning
    - Release: Automated changelog generation, GitHub releases
    """

    @staticmethod
    def generate_python_ci(
        python_versions: List[str] = None,
        dependencies: List[str] = None,
        test_command: str = "pytest",
        lint_command: str = "ruff check .",
        format_command: str = "ruff format --check .",
        type_check_command: str = "mypy .",
        publish: bool = False,
        coverage_threshold: int = 80,
    ) -> str:
        """
        Generate a Python CI workflow.

        Args:
            python_versions: Python versions to test
            dependencies: Dependency files to install
            test_command: Test command to run
            lint_command: Lint command to run
            format_command: Format check command
            type_check_command: Type check command
            publish: Whether to include PyPI publishing
            coverage_threshold: Minimum coverage percentage

        Returns:
            Workflow YAML content
        """
        if python_versions is None:
            python_versions = ["3.10", "3.11", "3.12"]
        if dependencies is None:
            dependencies = ["requirements.txt"]

        dep_install = "\n          ".join(f"pip install -r {dep}" for dep in dependencies)

        workflow = f"""# This workflow is auto-generated by AI_pro
# Do not edit manually - changes will be overwritten
name: Python CI

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main, develop]
  schedule:
    - cron: '0 2 * * 1'  # Weekly on Monday 2 AM

permissions:
  contents: read
  packages: read
  security-events: write

jobs:
  lint-and-format:
    name: Lint & Format
    runs-on: ubuntu-latest
    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '{python_versions[0]}'
          cache: 'pip'

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install ruff mypy
          {dep_install}

      - name: Check formatting
        run: {format_command}

      - name: Lint code
        run: {lint_command}

      - name: Type check
        run: {type_check_command}

  test:
    name: Test (Python ${{{{ matrix.python-version }}}})
    runs-on: ubuntu-latest
    strategy:
      fail-fast: false
      matrix:
        python-version: {python_versions}
    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Set up Python ${{{{ matrix.python-version }}}}
        uses: actions/setup-python@v5
        with:
          python-version: ${{{{ matrix.python-version }}}}
          cache: 'pip'

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install pytest pytest-cov
          {dep_install}

      - name: Run tests
        run: {test_command} --cov=./ --cov-report=xml --cov-fail-under={coverage_threshold}

      - name: Upload coverage
        uses: codecov/codecov-action@v4
        with:
          files: ./coverage.xml
          flags: unittests
          name: codecov-${{{{ matrix.python-version }}}}

      - name: Upload test results
        uses: actions/upload-artifact@v4
        if: always()
        with:
          name: test-results-${{{{ matrix.python-version }}}}
          path: |
            **/test-*.xml
            **/coverage.xml

"""

        if publish:
            workflow += f"""
  publish:
    name: Publish to PyPI
    needs: [lint-and-format, test]
    if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-latest
    permissions:
      id-token: write
    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '{python_versions[0]}'

      - name: Install build dependencies
        run: |
          python -m pip install --upgrade pip
          pip install build twine

      - name: Build package
        run: python -m build

      - name: Publish to PyPI
        uses: pypa/gh-action-pypi-publish@release/v1
"""

        return workflow

    @staticmethod
    def generate_docker_ci(
        dockerfile: str = "Dockerfile",
        image_name: str = "myapp",
        registry: str = "ghcr.io",
        platforms: List[str] = None,
        scan: bool = True,
    ) -> str:
        """
        Generate a Docker CI workflow.

        Args:
            dockerfile: Path to Dockerfile
            image_name: Docker image name
            registry: Container registry
            platforms: Target platforms
            scan: Whether to include security scanning

        Returns:
            Workflow YAML content
        """
        if platforms is None:
            platforms = ["linux/amd64", "linux/arm64"]

        scan_step = ""
        if scan:
            scan_step = """
      - name: Run Trivy vulnerability scanner
        uses: aquasecurity/trivy-action@master
        with:
          image-ref: ${{{{ steps.meta.outputs.tags }}}}
          format: 'sarif'
          output: 'trivy-results.sarif'

      - name: Upload Trivy scan results
        uses: github/codeql-action/upload-sarif@v3
        with:
          sarif_file: 'trivy-results.sarif'"""

        return f"""# This workflow is auto-generated by AI_pro
# Do not edit manually - changes will be overwritten
name: Docker CI

on:
  push:
    branches: [main]
    tags: ['v*']
  pull_request:
    branches: [main]

permissions:
  contents: read
  packages: write
  id-token: write
  security-events: write

jobs:
  build:
    name: Build & Push Docker Image
    runs-on: ubuntu-latest
    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Set up Docker Buildx
        uses: docker/setup-buildx-action@v3

      - name: Log in to Container Registry
        uses: docker/login-action@v3
        with:
          registry: {registry}
          username: ${{{{ github.actor }}}}
          password: ${{{{ secrets.GITHUB_TOKEN }}}}

      - name: Extract metadata
        id: meta
        uses: docker/metadata-action@v5
        with:
          images: {registry}/${{{{ github.repository }}}}/{image_name}
          tags: |
            type=ref,event=branch
            type=ref,event=pr
            type=semver,pattern={{version}}
            type=semver,pattern={{major}}.{{minor}}
            type=raw,value=latest,enable={{is_default_branch}}

      - name: Build and push
        uses: docker/build-push-action@v5
        with:
          context: .
          file: {dockerfile}
          platforms: {','.join(platforms)}
          push: ${{{{ github.event_name != 'pull_request' }}}}
          tags: ${{{{ steps.meta.outputs.tags }}}}
          labels: ${{{{ steps.meta.outputs.labels }}}}
          cache-from: type=gha
          cache-to: type=gha,mode=max{scan_step}

  test:
    name: Test Docker Image
    runs-on: ubuntu-latest
    needs: build
    if: github.event_name == 'pull_request'
    steps:
      - name: Pull test image
        run: docker pull {registry}/${{{{ github.repository }}}}/{image_name}:pr-${{{{ github.event.number }}}}

      - name: Run tests in container
        run: |
          docker run --rm {registry}/${{{{ github.repository }}}}/{image_name}:pr-${{{{ github.event.number }}}} pytest
"""

    @staticmethod
    def generate_release_workflow() -> str:
        """Generate a release automation workflow."""
        return """# This workflow is auto-generated by AI_pro
# Do not edit manually - changes will be overwritten
name: Release

on:
  push:
    tags:
      - 'v*'

permissions:
  contents: write
  issues: write
  pull-requests: write

jobs:
  release:
    name: Create Release
    runs-on: ubuntu-latest
    steps:
      - name: Checkout code
        uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Generate changelog
        id: changelog
        uses: mikepenz/release-changelog-builder-action@v4
        with:
          configuration: |
            changelog:
              categories:
                - title: "🚀 Features"
                  labels: ["feature", "enhancement"]
                - title: "🐛 Bug Fixes"
                  labels: ["bug", "fix"]
                - title: "📝 Documentation"
                  labels: ["documentation", "docs"]
                - title: "🔧 Maintenance"
                  labels: ["maintenance", "chore", "refactor"]
            template: |
              # ${{ version }} (${{ date }})
              ${{ changelog }}

      - name: Create Release
        uses: softprops/action-gh-release@v2
        with:
          body: ${{ steps.changelog.outputs.changelog }}
          draft: false
          prerelease: ${{ contains(github.ref, 'rc') || contains(github.ref, 'beta') || contains(github.ref, 'alpha') }}
          generate_release_notes: false
"""


class SystemAutomation(LoggerMixin):
    """
    System-level automation utilities.

    Provides safe command execution, backup, cleanup, and health checks.
    """

    @staticmethod
    def backup_directory(
        source: Union[str, Path],
        destination: Union[str, Path],
        exclude: List[str] = None,
    ) -> bool:
        """
        Create a backup of a directory.

        Args:
            source: Source directory path
            destination: Destination directory path
            exclude: Patterns to exclude

        Returns:
            True if successful, False otherwise
        """
        import shutil
        from datetime import datetime

        if exclude is None:
            exclude = ['__pycache__', '.git', '.venv', 'venv', 'node_modules', '*.pyc', '*.log']

        try:
            source_path = Path(source)
            dest_path = Path(destination)

            if not source_path.exists():
                raise SystemCommandError(
                    f"Source directory does not exist: {source}",
                    command="backup",
                )

            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_name = f"backup_{source_path.name}_{timestamp}"
            backup_path = dest_path / backup_name

            def ignore_patterns(dir_path, names):
                ignored = []
                for name in names:
                    for pattern in exclude:
                        if pattern.startswith('*'):
                            if name.endswith(pattern[1:]):
                                ignored.append(name)
                        elif name == pattern:
                            ignored.append(name)
                return ignored

            shutil.copytree(source_path, backup_path, ignore=ignore_patterns)
            logger.info("Backup created: %s", backup_path)
            return True

        except Exception as e:
            logger.exception("Backup failed")
            raise SystemCommandError(
                f"Backup failed: {e}",
                command="backup",
                cause=e,
            ) from e

    @staticmethod
    def clean_old_files(
        directory: Union[str, Path],
        pattern: str = "*.log",
        max_age_days: int = 30,
    ) -> int:
        """
        Clean old files matching pattern.

        Args:
            directory: Directory to clean
            pattern: File pattern to match
            max_age_days: Maximum file age in days

        Returns:
            Number of files cleaned
        """
        import glob
        from datetime import datetime, timedelta

        dir_path = Path(directory)
        if not dir_path.exists():
            raise SystemCommandError(
                f"Directory does not exist: {directory}",
                command="cleanup",
            )

        cutoff = datetime.now() - timedelta(days=max_age_days)
        cleaned = 0

        for file_path in glob.glob(str(dir_path / pattern)):
            try:
                path = Path(file_path)
                mtime = datetime.fromtimestamp(path.stat().st_mtime)
                if mtime < cutoff:
                    path.unlink()
                    cleaned += 1
                    logger.info("Removed old file: %s", file_path)
            except Exception as e:
                logger.error("Failed to remove %s: %s", file_path, e)

        return cleaned

    @staticmethod
    def run_command(
        command: str,
        cwd: Union[str, Path] = ".",
        timeout: int = 300,
        env: Dict[str, str] = None,
    ) -> Dict[str, Any]:
        """
        Run a shell command safely without shell=True.

        Args:
            command: Command to execute
            cwd: Working directory
            timeout: Timeout in seconds
            env: Environment variables

        Returns:
            Dictionary with success, returncode, stdout, stderr
        """
        import shlex

        try:
            # Split command safely
            args = shlex.split(command, posix=os.name == "posix")

            # Prepare environment
            full_env = os.environ.copy()
            if env:
                full_env.update(env)

            result = subprocess.run(
                args,
                cwd=str(cwd),
                env=full_env,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )

            return {
                "success": result.returncode == 0,
                "returncode": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
            }

        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "returncode": -1,
                "stdout": "",
                "stderr": f"Command timed out after {timeout} seconds",
            }
        except Exception as e:
            return {
                "success": False,
                "returncode": -1,
                "stdout": "",
                "stderr": str(e),
            }

    @staticmethod
    def health_check() -> Dict[str, Any]:
        """
        Perform system health check.

        Returns:
            Dictionary with health check results
        """
        checks = {
            "disk_space": SystemAutomation.run_command("df -h /"),
            "memory": SystemAutomation.run_command("free -h"),
            "cpu_load": SystemAutomation.run_command("uptime"),
            "processes": SystemAutomation.run_command("ps aux --sort=-%cpu | head -10"),
        }
        return checks


def create_sample_config() -> Dict[str, Any]:
    """Create a sample automation configuration."""
    return {
        "tasks": [
            {
                "id": "daily_backup",
                "name": "Daily Backup",
                "description": "Backup project directories",
                "schedule_type": "daily",
                "schedule_value": "02:00",
                "command": "python -m automation.automation backup",
                "working_dir": ".",
                "enabled": False,
                "max_retries": 2,
                "retry_delay": 300,
                "timeout": 1800,
                "environment": {},
                "tags": ["backup", "daily"],
            },
            {
                "id": "weekly_cleanup",
                "name": "Weekly Cleanup",
                "description": "Clean old log and temp files",
                "schedule_type": "weekly",
                "schedule_value": "sunday",
                "command": "python -m automation.automation cleanup",
                "working_dir": ".",
                "enabled": False,
                "max_retries": 1,
                "retry_delay": 60,
                "timeout": 600,
                "environment": {},
                "tags": ["cleanup", "weekly"],
            },
            {
                "id": "hourly_health_check",
                "name": "Hourly Health Check",
                "description": "Check system health and services",
                "schedule_type": "interval",
                "schedule_value": "1h",
                "command": "python -m automation.automation health-check",
                "working_dir": ".",
                "enabled": False,
                "max_retries": 3,
                "retry_delay": 60,
                "timeout": 120,
                "environment": {},
                "tags": ["health", "monitoring"],
            },
        ],
    }


def main() -> None:
    """Command-line interface for automation tools."""
    import argparse
    import sys

    parser = argparse.ArgumentParser(
        description="Professional Automation Tools",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Scheduler commands
    scheduler_parser = subparsers.add_parser("scheduler", help="Run task scheduler")
    scheduler_parser.add_argument(
        "--config",
        default="automation_config.json",
        help="Config file path",
    )
    scheduler_parser.add_argument(
        "--daemon",
        action="store_true",
        help="Run as daemon",
    )

    # Task management
    task_parser = subparsers.add_parser("task", help="Manage tasks")
    task_parser.add_argument(
        "action",
        choices=["add", "remove", "enable", "disable", "list", "run", "status"],
    )
    task_parser.add_argument("--id", help="Task ID")
    task_parser.add_argument("--name", help="Task name")
    task_parser.add_argument(
        "--config",
        default="automation_config.json",
        help="Config file path",
    )

    # GitHub Actions generator
    gh_parser = subparsers.add_parser("github-actions", help="Generate GitHub Actions workflows")
    gh_parser.add_argument(
        "type",
        choices=["python-ci", "docker-ci", "release"],
    )
    gh_parser.add_argument("--output", help="Output file path")
    gh_parser.add_argument(
        "--python-versions",
        nargs="+",
        default=["3.10", "3.11", "3.12"],
    )
    gh_parser.add_argument("--image-name", default="myapp")
    gh_parser.add_argument("--registry", default="ghcr.io")

    # System automation
    sys_parser = subparsers.add_parser("system", help="System automation utilities")
    sys_parser.add_argument(
        "action",
        choices=["backup", "cleanup", "health-check", "run"],
    )
    sys_parser.add_argument("--source", help="Source directory for backup")
    sys_parser.add_argument("--destination", help="Destination directory for backup")
    sys_parser.add_argument("--directory", help="Directory for cleanup")
    sys_parser.add_argument("--pattern", default="*.log", help="File pattern for cleanup")
    sys_parser.add_argument("--max-age", type=int, default=30, help="Max age in days")
    sys_parser.add_argument("--command", help="Command to run")

    # Config generator
    config_parser = subparsers.add_parser("init-config", help="Create sample configuration")
    config_parser.add_argument(
        "--output",
        default="automation_config.json",
        help="Output file path",
    )

    args = parser.parse_args()

    if args.command == "scheduler":
        scheduler = TaskScheduler(args.config)
        if args.daemon:
            print("Starting scheduler daemon...")
            scheduler.start()
            try:
                while True:
                    time.sleep(60)
            except KeyboardInterrupt:
                print("\nStopping scheduler...")
                scheduler.stop()
        else:
            print("Scheduler started (press Ctrl+C to stop)")
            scheduler.start()
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                scheduler.stop()

    elif args.command == "task":
        scheduler = TaskScheduler(args.config)

        if args.action == "list":
            for task in scheduler.tasks.values():
                status = "enabled" if task.enabled else "disabled"
                print(f"  {task.id}: {task.name} [{status}] - {task.schedule_type} {task.schedule_value}")

        elif args.action == "add":
            if not args.id or not args.name:
                print("Error: --id and --name required for add")
                return
            print("Use the config file to add tasks")

        elif args.action == "remove":
            if args.id:
                scheduler.remove_task(args.id)
                print(f"Removed task: {args.id}")

        elif args.action == "enable":
            if args.id:
                scheduler.enable_task(args.id, True)
                print(f"Enabled task: {args.id}")

        elif args.action == "disable":
            if args.id:
                scheduler.enable_task(args.id, False)
                print(f"Disabled task: {args.id}")

        elif args.action == "run":
            if args.id:
                execution = scheduler.run_task_now(args.id)
                print(f"Task executed: {execution.status.value}")
                if execution.output:
                    print(f"Output: {execution.output[:200]}...")
                if execution.error:
                    print(f"Error: {execution.error[:200]}...")

        elif args.action == "status":
            if args.id:
                status = scheduler.get_task_status(args.id)
                print(json.dumps(status, indent=2, ensure_ascii=False))

    elif args.command == "github-actions":
        generator = GitHubActionsGenerator()

        if args.type == "python-ci":
            workflow = generator.generate_python_ci(python_versions=args.python_versions)
        elif args.type == "docker-ci":
            workflow = generator.generate_docker_ci(image_name=args.image_name, registry=args.registry)
        elif args.type == "release":
            workflow = generator.generate_release_workflow()

        if args.output:
            with open(args.output, "w") as f:
                f.write(workflow)
            print(f"Workflow written to: {args.output}")
        else:
            print(workflow)

    elif args.command == "system":
        if args.action == "backup":
            if args.source and args.destination:
                success = SystemAutomation.backup_directory(args.source, args.destination)
                print(f"Backup {'successful' if success else 'failed'}")
            else:
                print("Error: --source and --destination required for backup")

        elif args.action == "cleanup":
            if args.directory:
                cleaned = SystemAutomation.clean_old_files(args.directory, args.pattern, args.max_age)
                print(f"Cleaned {cleaned} files")
            else:
                print("Error: --directory required for cleanup")

        elif args.action == "health-check":
            checks = SystemAutomation.health_check()
            print(json.dumps(checks, indent=2, ensure_ascii=False))

        elif args.action == "run":
            if args.command:
                result = SystemAutomation.run_command(args.command)
                print(json.dumps(result, indent=2, ensure_ascii=False))

    elif args.command == "init-config":
        config = create_sample_config()
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        print(f"Sample configuration created: {args.output}")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
