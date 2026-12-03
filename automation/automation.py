"""
Professional Automation Module
Provides scheduling, GitHub Actions workflow generation, and task automation capabilities.
"""

import os
import json
import subprocess
import schedule
import time
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass, asdict
from enum import Enum
import logging


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class TaskStatus(Enum):
    """Task execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class AutomationTask:
    """Represents an automated task."""
    id: str
    name: str
    description: str
    schedule_type: str  # 'interval', 'daily', 'weekly', 'monthly', 'cron'
    schedule_value: str  # e.g., '1h', '09:00', 'monday', '1 0 * * *'
    command: str
    working_dir: str = "."
    enabled: bool = True
    max_retries: int = 3
    retry_delay: int = 60  # seconds
    timeout: int = 3600  # seconds
    environment: Dict[str, str] = None
    tags: List[str] = None

    def __post_init__(self):
        if self.environment is None:
            self.environment = {}
        if self.tags is None:
            self.tags = []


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


class TaskScheduler:
    """
    Professional task scheduler with support for multiple schedule types,
    retry logic, and execution tracking.
    """

    def __init__(self, config_path: str = "automation_config.json"):
        self.config_path = Path(config_path)
        self.tasks: Dict[str, AutomationTask] = {}
        self.execution_history: List[TaskExecution] = []
        self.running = False
        self.scheduler_thread: Optional[threading.Thread] = None
        self._load_config()

    def _load_config(self):
        """Load tasks from configuration file."""
        if self.config_path.exists():
            try:
                with open(self.config_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for task_data in data.get("tasks", []):
                        task = AutomationTask(**task_data)
                        self.tasks[task.id] = task
                logger.info(f"Loaded {len(self.tasks)} tasks from {self.config_path}")
            except Exception as e:
                logger.error(f"Failed to load config: {e}")

    def save_config(self):
        """Save tasks to configuration file."""
        data = {
            "tasks": [asdict(task) for task in self.tasks.values()],
            "updated": datetime.now().isoformat()
        }
        with open(self.config_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        logger.info(f"Saved {len(self.tasks)} tasks to {self.config_path}")

    def add_task(self, task: AutomationTask):
        """Add a new automation task."""
        self.tasks[task.id] = task
        self.save_config()
        if self.running:
            self._schedule_task(task)
        logger.info(f"Added task: {task.name} ({task.id})")

    def remove_task(self, task_id: str):
        """Remove a task."""
        if task_id in self.tasks:
            del self.tasks[task_id]
            self.save_config()
            # Clear schedule for this task
            schedule.clear(task_id)
            logger.info(f"Removed task: {task_id}")

    def enable_task(self, task_id: str, enabled: bool = True):
        """Enable or disable a task."""
        if task_id in self.tasks:
            self.tasks[task_id].enabled = enabled
            self.save_config()
            if not enabled:
                schedule.clear(task_id)
            elif self.running:
                self._schedule_task(self.tasks[task_id])
            logger.info(f"Task {task_id} {'enabled' if enabled else 'disabled'}")

    def _schedule_task(self, task: AutomationTask):
        """Schedule a task based on its configuration."""
        if not task.enabled:
            return

        job = None
        if task.schedule_type == "interval":
            # Parse interval (e.g., "1h", "30m", "5s")
            value = task.schedule_value
            if value.endswith('h'):
                job = schedule.every(int(value[:-1])).hours
            elif value.endswith('m'):
                job = schedule.every(int(value[:-1])).minutes
            elif value.endswith('s'):
                job = schedule.every(int(value[:-1])).seconds
            else:
                job = schedule.every(int(value)).minutes

        elif task.schedule_type == "daily":
            job = schedule.every().day.at(task.schedule_value)

        elif task.schedule_type == "weekly":
            day = task.schedule_value.lower()
            if day in ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']:
                job = getattr(schedule.every(), day).at("09:00")

        elif task.schedule_type == "monthly":
            # Run on specific day of month at 09:00
            day = int(task.schedule_value)
            job = schedule.every().day.at("09:00")
            # We'll filter by day in the job function

        elif task.schedule_type == "cron":
            # For cron, we use a custom approach
            job = schedule.every().minute  # Check every minute

        if job:
            job.do(self._execute_task, task.id).tag(task.id)

    def _execute_task(self, task_id: str):
        """Execute a scheduled task."""
        if task_id not in self.tasks:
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
            start_time=datetime.now().isoformat()
        )
        self.execution_history.append(execution)

        logger.info(f"Executing task: {task.name}")

        try:
            # Prepare environment
            env = os.environ.copy()
            env.update(task.environment)

            # Execute command
            result = subprocess.run(
                task.command,
                shell=True,
                cwd=task.working_dir,
                env=env,
                capture_output=True,
                text=True,
                timeout=task.timeout
            )

            execution.end_time = datetime.now().isoformat()
            execution.duration = (
                datetime.fromisoformat(execution.end_time) -
                datetime.fromisoformat(execution.start_time)
            ).total_seconds()
            execution.output = result.stdout
            execution.error = result.stderr

            if result.returncode == 0:
                execution.status = TaskStatus.COMPLETED
                logger.info(f"Task completed: {task.name}")
            else:
                execution.status = TaskStatus.FAILED
                logger.error(f"Task failed: {task.name} - {result.stderr}")

        except subprocess.TimeoutExpired:
            execution.end_time = datetime.now().isoformat()
            execution.status = TaskStatus.FAILED
            execution.error = f"Task timed out after {task.timeout} seconds"
            logger.error(f"Task timeout: {task.name}")

        except Exception as e:
            execution.end_time = datetime.now().isoformat()
            execution.status = TaskStatus.FAILED
            execution.error = str(e)
            logger.error(f"Task error: {task.name} - {e}")

        # Handle retries
        if execution.status == TaskStatus.FAILED and execution.retry_count < task.max_retries:
            execution.retry_count += 1
            logger.info(f"Retrying task {task.name} (attempt {execution.retry_count})")
            time.sleep(task.retry_delay)
            self._execute_task(task_id)

    def _matches_cron(self, cron_expr: str) -> bool:
        """Simple cron expression matching (minute hour day month weekday)."""
        # This is a simplified version - for production use python-croniter
        parts = cron_expr.split()
        if len(parts) != 5:
            return False

        now = datetime.now()
        minute, hour, day, month, weekday = parts

        def match(field: str, value: int, max_val: int) -> bool:
            if field == '*':
                return True
            if '/' in field:
                base, step = field.split('/')
                if base == '*':
                    return value % int(step) == 0
            if ',' in field:
                return value in [int(x) for x in field.split(',')]
            if '-' in field:
                start, end = field.split('-')
                return int(start) <= value <= int(end)
            return value == int(field)

        return (match(minute, now.minute, 59) and
                match(hour, now.hour, 23) and
                match(day, now.day, 31) and
                match(month, now.month, 12) and
                match(weekday, now.weekday(), 6))

    def start(self):
        """Start the scheduler."""
        if self.running:
            return

        self.running = True
        for task in self.tasks.values():
            self._schedule_task(task)

        self.scheduler_thread = threading.Thread(target=self._run_scheduler, daemon=True)
        self.scheduler_thread.start()
        logger.info("Scheduler started")

    def _run_scheduler(self):
        """Run the scheduler loop."""
        while self.running:
            schedule.run_pending()
            time.sleep(1)

    def stop(self):
        """Stop the scheduler."""
        self.running = False
        if self.scheduler_thread:
            self.scheduler_thread.join(timeout=5)
        schedule.clear()
        logger.info("Scheduler stopped")

    def run_task_now(self, task_id: str) -> TaskExecution:
        """Manually trigger a task execution."""
        if task_id not in self.tasks:
            raise ValueError(f"Task not found: {task_id}")

        self._execute_task(task_id)
        return self.execution_history[-1]

    def get_execution_history(self, task_id: Optional[str] = None, limit: int = 50) -> List[TaskExecution]:
        """Get execution history."""
        history = self.execution_history
        if task_id:
            history = [e for e in history if e.task_id == task_id]
        return history[-limit:]

    def get_task_status(self, task_id: str) -> Dict[str, Any]:
        """Get current status of a task."""
        if task_id not in self.tasks:
            return {"error": "Task not found"}

        task = self.tasks[task_id]
        recent = self.get_execution_history(task_id, limit=1)

        return {
            "task": asdict(task),
            "last_execution": asdict(recent[0]) if recent else None,
            "next_run": self._get_next_run(task)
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


class GitHubActionsGenerator:
    """
    Generate professional GitHub Actions workflows for CI/CD pipelines.
    """

    @staticmethod
    def generate_python_ci(
        python_versions: List[str] = None,
        dependencies: List[str] = None,
        test_command: str = "pytest",
        lint_command: str = "ruff check .",
        format_command: str = "ruff format --check .",
        type_check_command: str = "mypy .",
        publish: bool = False
    ) -> str:
        """Generate a Python CI workflow."""

        if python_versions is None:
            python_versions = ["3.10", "3.11", "3.12"]
        if dependencies is None:
            dependencies = ["requirements.txt"]

        workflow = f"""name: Python CI

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main, develop]
  schedule:
    - cron: '0 2 * * 1'  # Weekly on Monday 2 AM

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

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install ruff mypy
          {" ".join(f"pip install -r {dep}" for dep in dependencies)}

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
      matrix:
        python-version: {python_versions}
    steps:
      - name: Checkout code
        uses: actions/checkout@v4

      - name: Set up Python ${{{{ matrix.python-version }}}}
        uses: actions/setup-python@v5
        with:
          python-version: ${{{{ matrix.python-version }}}}

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          pip install pytest pytest-cov
          {" ".join(f"pip install -r {dep}" for dep in dependencies)}

      - name: Run tests
        run: {test_command} --cov=./ --cov-report=xml

      - name: Upload coverage
        uses: codecov/codecov-action@v4
        with:
          files: ./coverage.xml
          flags: unittests
          name: codecov-${{{{ matrix.python-version }}}}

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
        platforms: List[str] = None
    ) -> str:
        """Generate a Docker CI workflow."""

        if platforms is None:
            platforms = ["linux/amd64", "linux/arm64"]

        return f"""name: Docker CI

on:
  push:
    branches: [main]
    tags: ['v*']
  pull_request:
    branches: [main]

jobs:
  build:
    name: Build & Push Docker Image
    runs-on: ubuntu-latest
    permissions:
      contents: read
      packages: write
      id-token: write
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
          cache-to: type=gha,mode=max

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
        return """name: Release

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


class SystemAutomation:
    """
    System-level automation utilities.
    """

    @staticmethod
    def backup_directory(source: str, destination: str, exclude: List[str] = None) -> bool:
        """Create a backup of a directory."""
        import shutil
        from datetime import datetime

        if exclude is None:
            exclude = ['__pycache__', '.git', '.venv', 'venv', 'node_modules', '*.pyc', '*.log']

        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_name = f"backup_{Path(source).name}_{timestamp}"
            backup_path = Path(destination) / backup_name

            def ignore_patterns(dir, names):
                ignored = []
                for name in names:
                    for pattern in exclude:
                        if pattern.startswith('*'):
                            if name.endswith(pattern[1:]):
                                ignored.append(name)
                        elif name == pattern:
                            ignored.append(name)
                return ignored

            shutil.copytree(source, backup_path, ignore=ignore_patterns)
            logger.info(f"Backup created: {backup_path}")
            return True
        except Exception as e:
            logger.error(f"Backup failed: {e}")
            return False

    @staticmethod
    def clean_old_files(directory: str, pattern: str, max_age_days: int = 30) -> int:
        """Clean old files matching pattern."""
        import glob
        from datetime import datetime, timedelta

        cutoff = datetime.now() - timedelta(days=max_age_days)
        cleaned = 0

        for file_path in glob.glob(os.path.join(directory, pattern)):
            try:
                mtime = datetime.fromtimestamp(os.path.getmtime(file_path))
                if mtime < cutoff:
                    os.remove(file_path)
                    cleaned += 1
                    logger.info(f"Removed old file: {file_path}")
            except Exception as e:
                logger.error(f"Failed to remove {file_path}: {e}")

        return cleaned

    @staticmethod
    def run_command(command: str, cwd: str = ".", timeout: int = 300) -> Dict[str, Any]:
        """Run a shell command and return structured result."""
        try:
            result = subprocess.run(
                command,
                shell=True,
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            return {
                "success": result.returncode == 0,
                "returncode": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr
            }
        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "returncode": -1,
                "stdout": "",
                "stderr": f"Command timed out after {timeout} seconds"
            }
        except Exception as e:
            return {
                "success": False,
                "returncode": -1,
                "stdout": "",
                "stderr": str(e)
            }


def create_sample_config():
    """Create a sample automation configuration."""
    config = {
        "tasks": [
            {
                "id": "daily_backup",
                "name": "Daily Backup",
                "description": "Backup project directories",
                "schedule_type": "daily",
                "schedule_value": "02:00",
                "command": "python -m automation.automation backup",
                "working_dir": ".",
                "enabled": True,
                "max_retries": 2,
                "retry_delay": 300,
                "timeout": 1800,
                "environment": {},
                "tags": ["backup", "daily"]
            },
            {
                "id": "weekly_cleanup",
                "name": "Weekly Cleanup",
                "description": "Clean old log and temp files",
                "schedule_type": "weekly",
                "schedule_value": "sunday",
                "command": "python -m automation.automation cleanup",
                "working_dir": ".",
                "enabled": True,
                "max_retries": 1,
                "retry_delay": 60,
                "timeout": 600,
                "environment": {},
                "tags": ["cleanup", "weekly"]
            },
            {
                "id": "hourly_health_check",
                "name": "Hourly Health Check",
                "description": "Check system health and services",
                "schedule_type": "interval",
                "schedule_value": "1h",
                "command": "python -m automation.automation health-check",
                "working_dir": ".",
                "enabled": True,
                "max_retries": 3,
                "retry_delay": 60,
                "timeout": 120,
                "environment": {},
                "tags": ["health", "monitoring"]
            }
        ]
    }

    return config


def main():
    """Command-line interface for automation tools."""
    import argparse

    parser = argparse.ArgumentParser(description="Professional Automation Tools")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Scheduler commands
    scheduler_parser = subparsers.add_parser("scheduler", help="Run task scheduler")
    scheduler_parser.add_argument("--config", default="automation_config.json", help="Config file path")
    scheduler_parser.add_argument("--daemon", action="store_true", help="Run as daemon")

    # Task management
    task_parser = subparsers.add_parser("task", help="Manage tasks")
    task_parser.add_argument("action", choices=["add", "remove", "enable", "disable", "list", "run", "status"])
    task_parser.add_argument("--id", help="Task ID")
    task_parser.add_argument("--name", help="Task name")
    task_parser.add_argument("--config", default="automation_config.json", help="Config file path")

    # GitHub Actions generator
    gh_parser = subparsers.add_parser("github-actions", help="Generate GitHub Actions workflows")
    gh_parser.add_argument("type", choices=["python-ci", "docker-ci", "release"])
    gh_parser.add_argument("--output", help="Output file path")
    gh_parser.add_argument("--python-versions", nargs="+", default=["3.10", "3.11", "3.12"])
    gh_parser.add_argument("--image-name", default="myapp")
    gh_parser.add_argument("--registry", default="ghcr.io")

    # System automation
    sys_parser = subparsers.add_parser("system", help="System automation utilities")
    sys_parser.add_argument("action", choices=["backup", "cleanup", "health-check", "run"])
    sys_parser.add_argument("--source", help="Source directory for backup")
    sys_parser.add_argument("--destination", help="Destination directory for backup")
    sys_parser.add_argument("--directory", help="Directory for cleanup")
    sys_parser.add_argument("--pattern", default="*.log", help="File pattern for cleanup")
    sys_parser.add_argument("--max-age", type=int, default=30, help="Max age in days")
    sys_parser.add_argument("--command", help="Command to run")

    # Config generator
    config_parser = subparsers.add_parser("init-config", help="Create sample configuration")
    config_parser.add_argument("--output", default="automation_config.json", help="Output file path")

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
            # Interactive task creation would go here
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
            with open(args.output, 'w') as f:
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
            # Simple health check
            checks = {
                "disk_space": SystemAutomation.run_command("df -h /"),
                "memory": SystemAutomation.run_command("free -h"),
                "cpu_load": SystemAutomation.run_command("uptime"),
                "processes": SystemAutomation.run_command("ps aux --sort=-%cpu | head -10")
            }
            print(json.dumps(checks, indent=2, ensure_ascii=False))

        elif args.action == "run":
            if args.command:
                result = SystemAutomation.run_command(args.command)
                print(json.dumps(result, indent=2, ensure_ascii=False))

    elif args.command == "init-config":
        config = create_sample_config()
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        print(f"Sample configuration created: {args.output}")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
