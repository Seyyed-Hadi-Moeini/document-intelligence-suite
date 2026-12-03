# AI_pro - Professional AI Project Suite

A comprehensive collection of professional Python tools for PDF analysis, automation, and REST API services.

## Project Structure

```
AI_pro/
├── pdf_analyzer/          # PDF text extraction and analysis toolkit
│   ├── analyzer.py        # Main PDF analyzer with multiple backends
│   ├── test_analyzer.py   # Test suite
│   └── requirements.txt   # Dependencies
├── automation/            # Professional automation tools
│   ├── automation.py      # Task scheduler, GitHub Actions generator, system utils
│   ├── automation_config.json  # Sample task configuration
│   └── requirements.txt   # Dependencies
├── api/                   # FastAPI REST API
│   ├── main.py           # Main API with all endpoints
│   ├── test_api.py       # Test suite
│   └── requirements.txt  # Dependencies
├── PROJECT_SUMMARY.md    # This file
└── README.md             # Project overview
```

## Components

### 1. PDF Analyzer (`pdf_analyzer/`)

A professional PDF text extraction and analysis toolkit supporting multiple backends:

- **Backends**: pypdf, pdfplumber, PyMuPDF
- **Features**:
  - Text extraction from PDF files
  - Metadata extraction (author, title, subject, dates, etc.)
  - Comprehensive text analysis:
    - Word/sentence/paragraph counts
    - Readability scores (Flesch-Kincaid)
    - Keyword extraction
    - Language detection
    - Word frequency analysis
  - Extractive summarization
  - JSON export of results
  - Command-line interface

**Usage**:
```python
from pdf_analyzer.analyzer import PDFAnalyzer

analyzer = PDFAnalyzer(backend="pypdf")
result = analyzer.analyze_pdf("document.pdf")
analyzer.save_analysis("document.pdf", "analysis.json")
```

### 2. Automation Suite (`automation/`)

Professional automation tools for CI/CD, scheduling, and system management:

- **Task Scheduler**: Cron-like scheduling with multiple schedule types (interval, daily, weekly, monthly, cron)
- **Retry Logic**: Configurable retries with exponential backoff
- **Execution Tracking**: Full history with status, timing, and output
- **GitHub Actions Generator**: Professional workflow templates for:
  - Python CI (multi-version testing, linting, type checking, coverage)
  - Docker CI (multi-platform builds, registry push)
  - Release Automation (changelog generation, GitHub releases)
- **System Utilities**: Backup, cleanup, health checks, command execution

**Usage**:
```python
from automation.automation import TaskScheduler, GitHubActionsGenerator

# Schedule tasks
scheduler = TaskScheduler("config.json")
scheduler.start()

# Generate GitHub Actions
generator = GitHubActionsGenerator()
workflow = generator.generate_python_ci(python_versions=["3.10", "3.11", "3.12"])
```

### 3. REST API (`api/`)

FastAPI-based REST API providing unified access to all components:

**Endpoints**:
- **Health**: `GET /health`, `GET /`
- **PDF Analysis**: 
  - `POST /api/v1/pdf/analyze` - Analyze uploaded PDF
  - `POST /api/v1/pdf/analyze/async` - Async analysis
  - `GET /api/v1/pdf/analyze/{task_id}` - Get async result
- **Automation**:
  - `GET/POST /api/v1/automation/tasks` - List/create tasks
  - `GET/PUT/DELETE /api/v1/automation/tasks/{id}` - Task CRUD
  - `POST /api/v1/automation/tasks/{id}/run` - Manual execution
  - `GET /api/v1/automation/tasks/{id}/history` - Execution history
- **GitHub Actions**:
  - `POST /api/v1/github-actions/generate` - Generate workflows
- **System**:
  - `POST /api/v1/system/command` - Execute commands
  - `POST /api/v1/system/backup` - Directory backup
  - `POST /api/v1/system/cleanup` - Clean old files
  - `GET /api/v1/system/health` - System health

**Run API**:
```bash
python -m api.main
# Or with uvicorn
uvicorn api.main:app --host 0.0.0.0 --port 8000
```

## Installation

```bash
# Core dependencies
pip install pypdf schedule fastapi uvicorn pydantic python-multipart httpx pytest pytest-cov

# Optional PDF backends
pip install pdfplumber pymupdf

# Development
pip install ruff mypy
```

## Testing

```bash
# Run PDF analyzer tests
python -m pdf_analyzer.test_analyzer

# Test automation components
python -m automation.automation init-config

# Test API (requires pydantic v2 compatibility)
python -m api.test_api
```

## Configuration

### Automation Config (`automation/automation_config.json`)

```json
{
  "tasks": [
    {
      "id": "daily_backup",
      "name": "Daily Backup",
      "schedule_type": "daily",
      "schedule_value": "02:00",
      "command": "python backup_script.py",
      "enabled": true,
      "max_retries": 2,
      "timeout": 1800
    }
  ]
}
```

### Schedule Types

| Type | Value Format | Example |
|------|-------------|---------|
| interval | `1h`, `30m`, `5s` | `"1h"` for hourly |
| daily | `HH:MM` (24h) | `"02:00"` |
| weekly | `monday`...`sunday` | `"sunday"` |
| monthly | Day number (1-31) | `"1"` for 1st |
| cron | Standard cron expression | `"0 2 * * 1"` |

## GitHub Actions Workflows

Generate professional CI/CD pipelines:

```bash
# Python CI
python -m automation.automation github-actions python-ci --output .github/workflows/ci.yml

# Docker CI
python -m automation.automation github-actions docker-ci --image-name myapp

# Release
python -m automation.automation github-actions release --output .github/workflows/release.yml
```

## Development

### Code Quality

```bash
# Format (if ruff available)
ruff format .

# Lint
ruff check .

# Type check
mypy .
```

### Adding New Features

1. Create feature branch
2. Add implementation in appropriate module
3. Add tests
4. Update documentation
5. Submit PR

## License

MIT License - See LICENSE file for details.

## Author

AI_pro - Professional AI Development Suite
