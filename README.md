# 📄 Document Intelligence Suite

**A professional-grade Python toolkit for PDF analysis, workflow automation, and REST API services.**

[![Python Version](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12-blue.svg)](https://www.python.org/downloads/)
[![Tests](https://github.com/Seyyed-Hadi-Moeini/document-intelligence-suite/actions/workflows/ci.yml/badge.svg)](https://github.com/Seyyed-Hadi-Moeini/document-intelligence-suite/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109.0-009688.svg?logo=fastapi)](https://fastapi.tiangolo.com/)
[![Code Style: Ruff](https://img.shields.io/badge/code%20style-ruff-000000.svg)](https://github.com/astral-sh/ruff)
[![Type Checked: MyPy](https://img.shields.io/badge/type%20checked-mypy-5178c6.svg)](https://mypy-lang.org/)
[![Tests](https://img.shields.io/badge/github%20actions%20workflow-green.svg)](https://github.com/Seyyed-Hadi-Moeini/document-intelligence-suite/actions/workflows/ci.yml)

---

## 🌟 Overview

**Document Intelligence Suite** is a modular Python project providing three core capabilities:

| Module | Description | Key Features |
|--------|-------------|--------------|
| **PDF Analyzer** | Multi-backend PDF text extraction & analysis | pypdf, pdfplumber, PyMuPDF • Metadata extraction • Readability scoring • Keyword extraction • Language detection • Extractive summarization |
| **Automation Engine** | Professional task scheduling & CI/CD generation | Interval/daily/weekly/monthly/cron schedules • Retry logic with exponential backoff • GitHub Actions workflow generator (Python CI, Docker CI, Release) • System utilities (backup, cleanup, health checks) |
| **REST API** | FastAPI-based unified service layer | Async PDF analysis • Task management • Workflow generation • System operations • OpenAPI docs • Dependency injection • Custom error handling |

---

## 🏗️ Architecture

```mermaid
graph TB
    subgraph "External Clients"
        A[HTTP Clients] --> B[FastAPI REST API]
        C[CLI Users] --> D[PDF Analyzer CLI]
        E[Automation Users] --> F[Automation CLI]
    end

    subgraph "API Layer"
        B --> G[PDF Analysis Endpoints]
        B --> H[Automation Endpoints]
        B --> I[GitHub Actions Endpoints]
        B --> J[System Endpoints]
    end

    subgraph "Core Services"
        G --> K[PDF Analyzer Service]
        H --> L[Task Scheduler]
        I --> M[Workflow Generator]
        J --> N[System Automation]
    end

    subgraph "Shared Infrastructure"
        K --> O[Shared Text Processing]
        L --> O
        M --> O
        N --> O
        O --> P[Configuration]
        O --> Q[Logging]
        O --> R[Custom Exceptions]
    end

    subgraph "External Integrations"
        K --> S[(pypdf / pdfplumber / PyMuPDF)]
        L --> T[(schedule)]
        M --> U[GitHub Actions]
        N --> V[System Commands]
    end

    style B fill:#009688,color:#fff
    style K fill:#2196F3,color:#fff
    style L fill:#FF9800,color:#fff
    style M fill:#9C27B0,color:#fff
    style O fill:#607D8B,color:#fff
```

---

## ✨ Features

### 📄 PDF Analyzer (`pdf_analyzer/`)
- **Multiple Extraction Backends**: Choose between `pypdf` (default), `pdfplumber`, or `PyMuPDF`
- **Metadata Extraction**: Author, title, subject, creator, producer, creation/modification dates
- **Comprehensive Text Analysis**:
  - Character, word, sentence, paragraph counts
  - Average words per sentence & sentences per paragraph
  - Flesch-Kincaid readability scoring
  - Keyword extraction with stop-word filtering
  - Language detection (English, Persian, extensible)
- **Extractive Summarization**: TF-IDF-style sentence scoring with position bias
- **JSON Export**: Full analysis results in structured format
- **CLI Interface**: `python -m pdf_analyzer.analyzer document.pdf -s -o result.json`

### ⚙️ Automation Engine (`automation/`)
- **Flexible Scheduling**: Interval (`1h`, `30m`, `5s`), Daily (`02:00`), Weekly (`monday`), Monthly (`1`), Cron (`0 2 * * *`)
- **Robust Execution**: Retry logic with exponential backoff, timeout handling, execution history
- **GitHub Actions Generator**: Professional CI/CD workflows for Python, Docker, and Release automation
- **System Utilities**: Directory backup with exclusion patterns, log cleanup, health checks
- **CLI Management**: `python -m automation.automation task list`, `github-actions python-ci`

### 🌐 REST API (`api/`)
- **Endpoints**:
  - `POST /api/v1/pdf/analyze` - Synchronous PDF analysis
  - `POST /api/v1/pdf/analyze/async` - Async analysis with polling
  - `GET /api/v1/automation/tasks` - CRUD for scheduled tasks
  - `POST /api/v1/automation/tasks/{id}/run` - Manual task execution
  - `POST /api/v1/github-actions/generate` - Workflow generation
  - `POST /api/v1/system/command` - Safe command execution
- **Production Features**: Dependency injection, custom exception handlers, Pydantic validation, CORS, OpenAPI docs at `/docs`

---

## 🚀 Quick Start

### Prerequisites
- Python 3.10+
- Docker (optional, for containerized deployment)

### Option 1: Local Development

```bash
# Clone the repository
git clone https://github.com/Seyyed-Hadi-Moeini/document-intelligence-suite.git
cd document-intelligence-suite

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install --upgrade pip
pip install -e ".[dev]"  # Includes dev tools: pytest, ruff, mypy

# Run tests
pytest -v

# Start API server
python -m api.main
# API available at http://localhost:8000/docs
```

### Option 2: Docker

```bash
# Build image
docker build -t document-intelligence-suite .

# Run API container
docker run -d \
  -p 8000:8000 \
  -v $(pwd)/automation:/app/automation \
  -v $(pwd)/pdf_analyzer:/app/pdf_analyzer \
  --name dis-api \
  document-intelligence-suite

# API available at http://localhost:8000/docs
```

### Option 3: Docker Compose (with optional services)

```yaml
# docker-compose.yml
version: '3.8'
services:
  api:
    build: .
    ports:
      - "8000:8000"
    volumes:
      - ./automation:/app/automation
      - ./pdf_analyzer:/app/pdf_analyzer
    environment:
      - LOG_LEVEL=INFO
      - AUTOMATION_ENABLED=true
```

```bash
docker-compose up -d
```

---

## 📖 Usage Examples

### PDF Analysis (Python)

```python
from pdf_analyzer.analyzer import PDFAnalyzer

# Initialize with preferred backend
analyzer = PDFAnalyzer(backend="pypdf")  # or "pdfplumber", "pymupdf"

# Full analysis
result = analyzer.analyze_pdf("document.pdf")

# Access results
print(f"Pages: {result['metadata']['page_count']}")
print(f"Words: {result['analysis']['total_words']}")
print(f"Keywords: {result['analysis']['top_keywords']}")
print(f"Readability: {result['analysis']['readability_score']}")

# Generate summary
summary = analyzer.summarize(result["text"], max_sentences=3)
print(f"Summary: {summary}")

# Save to JSON
analyzer.save_analysis("document.pdf", "analysis.json")
```

### Task Scheduling

```python
from automation.automation import TaskScheduler, AutomationTask

scheduler = TaskScheduler("config.json")

# Create a daily backup task
backup_task = AutomationTask(
    id="daily_backup",
    name="Daily Backup",
    description="Backup project directories",
    schedule_type="daily",
    schedule_value="02:00",
    command="python backup_script.py",
    working_dir="/project",
    enabled=True,
    max_retries=3,
    retry_delay=60,
    timeout=1800,
)

scheduler.add_task(backup_task)
scheduler.start()
```

### Generate GitHub Actions Workflow

```python
from automation.automation import GitHubActionsGenerator

generator = GitHubActionsGenerator()

# Python CI with multi-version testing
workflow = generator.generate_python_ci(
    python_versions=["3.10", "3.11", "3.12"],
    dependencies=["requirements.txt", "requirements-dev.txt"],
    test_command="pytest --cov=./",
    lint_command="ruff check .",
    format_command="ruff format --check .",
    type_check_command="mypy .",
    publish=True,
)

with open(".github/workflows/ci.yml", "w") as f:
    f.write(workflow)
```

### REST API Usage

```bash
# Health check
curl http://localhost:8000/health

# Analyze PDF (sync)
curl -X POST http://localhost:8000/api/v1/pdf/analyze \
  -F "file=@document.pdf" \
  -F "extract_metadata=true" \
  -F "analyze_text=true" \
  -F "summarize=true"

# Analyze PDF (async)
curl -X POST http://localhost:8000/api/v1/pdf/analyze/async \
  -F "file=@large_document.pdf"

# Poll for result
curl http://localhost:8000/api/v1/pdf/analyze/{task_id}

# Create automation task
curl -X POST http://localhost:8000/api/v1/automation/tasks \
  -H "Content-Type: application/json" \
  -d '{
    "id": "nightly_build",
    "name": "Nightly Build",
    "schedule_type": "cron",
    "schedule_value": "0 2 * * *",
    "command": "python build.py"
  }'

# Generate GitHub Actions workflow
curl -X POST http://localhost:8000/api/v1/github-actions/generate \
  -H "Content-Type: application/json" \
  -d '{"workflow_type": "python-ci"}'
```

---

## 🧪 Testing

```bash
# Run all tests
pytest -v

# Run with coverage
pytest --cov=pdf_analyzer --cov=automation --cov=api --cov=shared

# Run specific module tests
pytest pdf_analyzer/test_analyzer.py -v
pytest automation/test_automation.py -v
pytest api/test_api.py -v

# Type checking
mypy .

# Linting
ruff check .
ruff format .
```

---

## 📁 Project Structure

```
document-intelligence-suite/
├── .github/
│   └── workflows/
│       └── ci.yml              # CI/CD pipeline
├── api/
│   ├── main.py                 # FastAPI application
│   ├── test_api.py             # API tests
│   └── requirements.txt
├── automation/
│   ├── automation.py           # Scheduler, workflows, system utils
│   ├── test_automation.py      # Automation tests
│   ├── automation_config.json  # Sample task configuration
│   └── requirements.txt
├── pdf_analyzer/
│   ├── analyzer.py             # PDF extraction & analysis
│   ├── test_analyzer.py        # PDF analyzer tests
│   └── requirements.txt
├── shared/
│   ├── config.py               # Pydantic settings
│   ├── exceptions.py           # Custom exception hierarchy
│   ├── logging.py              # Centralized logging
│   └── text.py                 # Text processing utilities
├── .pre-commit-config.yaml     # Pre-commit hooks
├── pyproject.toml              # Project configuration
├── CONTRIBUTING.md             # Contribution guidelines
├── LICENSE                     # MIT License
└── README.md                   # This file
```

---

## 🛠️ Development

### Code Quality Standards
- **Type Hints**: All public functions must have type annotations
- **Documentation**: Docstrings for all classes and public methods
- **Testing**: Minimum 90% coverage for new code
- **Linting**: Ruff for fast linting & formatting
- **Type Checking**: MyPy in strict mode

### Pre-commit Hooks
```bash
pre-commit install
# Runs on every commit: ruff, mypy, bandit, gitleaks
```

### Adding a New Feature
1. Create feature branch: `git checkout -b feat/amazing-feature`
2. Implement with tests
3. Run full test suite: `pytest`
4. Check types: `mypy .`
5. Format code: `ruff format .`
6. Submit PR with description

---

## 📄 License

This project is licensed under the **MIT License** - see the [LICENSE](LICENSE) file for details.

---

## 🤝 Contributing

We welcome contributions! Please read our [Contributing Guidelines](CONTRIBUTING.md) for details on:
- Code of conduct
- Development setup
- Pull request process
- Coding standards
- Testing requirements

---

## 📧 Support

- **Issues**: [GitHub Issues](https://github.com/Seyyed-Hadi-Moeini/document-intelligence-suite/issues)
- **Discussions**: [GitHub Discussions](https://github.com/Seyyed-Hadi-Moeini/document-intelligence-suite/discussions)
- **Security**: Report vulnerabilities privately via GitHub Security Advisories

---

## 🙏 Acknowledgments

- [pypdf](https://github.com/py-pdf/pypdf) - PDF reading library
- [pdfplumber](https://github.com/jsvine/pdfplumber) - PDF text extraction
- [PyMuPDF](https://github.com/pymupdf/PyMuPDF) - High-performance PDF processing
- [FastAPI](https://fastapi.tiangolo.com/) - Modern web framework
- [schedule](https://github.com/dbader/schedule) - Python job scheduling
- [Ruff](https://github.com/astral-sh/ruff) - Fast Python linter

---

<div align="center">
  <strong>Built with ❤️ for developers who value quality tooling</strong>
</div>
