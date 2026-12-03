# Contributing to Document Intelligence Suite

Thank you for your interest in contributing! This document outlines the guidelines and workflow for contributing to this project.

## 📋 Table of Contents

- [Code of Conduct](#code-of-conduct)
- [Getting Started](#getting-started)
- [Development Setup](#development-setup)
- [Making Changes](#making-changes)
- [Testing](#testing)
- [Code Quality](#code-quality)
- [Pull Request Process](#pull-request-process)
- [Release Process](#release-process)

---

## 🤝 Code of Conduct

This project adheres to the [Contributor Covenant Code of Conduct](https://www.contributor-covenant.org/version/2/1/code_of_conduct/). By participating, you are expected to uphold this code. Please report unacceptable behavior to the project maintainers.

---

## 🚀 Getting Started

### Prerequisites

- Python 3.10, 3.11, or 3.12
- Git
- Docker (optional, for containerized testing)

### Quick Setup

```bash
# 1. Fork the repository on GitHub
# 2. Clone your fork
git clone https://github.com/YOUR_USERNAME/document-intelligence-suite.git
cd document-intelligence-suite

# 3. Add upstream remote
git remote add upstream https://github.com/Seyyed-Hadi-Moeini/document-intelligence-suite.git

# 4. Create a feature branch
git checkout -b feat/your-feature-name

# 5. Set up development environment
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install --upgrade pip
pip install -e ".[dev]"

# 6. Install pre-commit hooks
pre-commit install

# 7. Verify setup
pytest -v
```

---

## 🛠️ Development Setup

### Project Structure

```
document-intelligence-suite/
├── api/              # FastAPI REST API
├── automation/       # Task scheduler & workflow generator
├── pdf_analyzer/     # PDF extraction & analysis
├── shared/           # Common utilities (config, logging, exceptions, text)
├── tests/            # Integration tests (future)
└── .github/          # CI/CD workflows
```

### Dependencies

| Environment | Command |
|-------------|---------|
| Core | `pip install -e .` |
| Development | `pip install -e ".[dev]"` |
| PDF Backends | `pip install -e ".[pdf]"` |
| All | `pip install -e ".[all]"` |

### Configuration

Copy `.env.example` to `.env` and adjust:

```bash
cp .env.example .env
# Edit .env with your settings
```

---

## ✨ Making Changes

### Branch Naming

| Type | Pattern | Example |
|------|---------|---------|
| Feature | `feat/` | `feat/pdf-plumber-support` |
| Bug Fix | `fix/` | `fix/memory-leak-analyzer` |
| Documentation | `docs/` | `docs/api-examples` |
| Refactoring | `refactor/` | `refactor/shared-config` |
| Tests | `test/` | `test/automation-coverage` |
| Chore | `chore/` | `chore/update-deps` |

### Commit Messages

Follow [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>[optional scope]: <description>

[optional body]

[optional footer(s)]
```

**Types**: `feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`, `perf`, `ci`

**Examples**:
```
feat(analyzer): add support for pdfplumber backend
fix(api): handle empty file upload gracefully
docs(readme): add Docker Compose example
refactor(shared): extract text utilities to shared module
test(automation): add edge cases for cron scheduling
```

---

## 🧪 Testing

### Running Tests

```bash
# All tests
pytest -v

# Specific module
pytest pdf_analyzer/test_analyzer.py -v
pytest automation/test_automation.py -v
pytest api/test_api.py -v

# With coverage
pytest --cov=pdf_analyzer --cov=automation --cov=api --cov=shared --cov-report=html

# Parallel execution
pytest -n auto

# Watch mode (requires pytest-watch)
ptw
```

### Test Guidelines

1. **Unit Tests**: Test individual functions/classes in isolation with mocks
2. **Integration Tests**: Test module interactions (place in `tests/`)
3. **Edge Cases**: Always test empty inputs, invalid data, boundary conditions
4. **Async Tests**: Use `pytest-asyncio` for async functions
5. **Fixtures**: Use conftest.py for shared fixtures

### Writing Good Tests

```python
# Good test example
def test_analyze_text_with_persian_content():
    """Test language detection for Persian text."""
    analyzer = PDFAnalyzer(backend="pypdf")
    text = "این یک متن نمونه به زبان فارسی است."
    
    analysis = analyzer.analyze_text(text)
    
    assert analysis.language == "fa"
    assert analysis.total_words > 0

# Bad test example (too vague)
def test_analyzer():
    analyzer = PDFAnalyzer()
    result = analyzer.analyze_pdf("test.pdf")
    assert result is not None
```

---

## 🎨 Code Quality

### Type Hints

**Required** for all public APIs:

```python
from typing import List, Optional, Dict, Any
from pathlib import Path

def analyze_pdf(
    self,
    pdf_path: Union[str, Path],
    extract_metadata: bool = True,
) -> Dict[str, Any]:
    """Analyze PDF and return structured results."""
    ...
```

### Docstrings

Use Google-style docstrings for all public classes and methods:

```python
class PDFAnalyzer:
    """Professional PDF text extraction and analysis tool.
    
    Supports multiple extraction backends and comprehensive text analysis.
    
    Attributes:
        backend: The extraction backend to use ('pypdf', 'pdfplumber', 'pymupdf')
        settings: Application settings instance
        
    Example:
        >>> analyzer = PDFAnalyzer(backend="pypdf")
        >>> result = analyzer.analyze_pdf("document.pdf")
    """
    
    def extract_text(self, pdf_path: str) -> str:
        """Extract text from a PDF file.
        
        Args:
            pdf_path: Path to the PDF file
            
        Returns:
            Extracted text as string
            
        Raises:
            PDFExtractionError: If extraction fails
            FileNotFoundError: If PDF file does not exist
        """
        ...
```

### Linting & Formatting

```bash
# Check for issues
ruff check .

# Auto-fix issues
ruff check . --fix

# Format code
ruff format .

# Type checking
mypy .

# Security scanning
bandit -r . -x test_*.py
```

### Pre-commit Hooks

Configured in `.pre-commit-config.yaml`:

- **Ruff**: Linting & formatting
- **MyPy**: Static type checking
- **Bandit**: Security issues
- **Gitleaks**: Secret detection
- **Standard hooks**: Trailing whitespace, EOF, YAML/TOML/JSON validation

---

## 🔀 Pull Request Process

### Before Submitting

1. **Sync with upstream**:
   ```bash
   git fetch upstream
   git rebase upstream/main
   ```

2. **Run full test suite**:
   ```bash
   pytest -v
   mypy .
   ruff check .
   ```

3. **Update documentation** if needed

4. **Add tests** for new functionality

### PR Template

```markdown
## Description
Brief description of changes

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Breaking change
- [ ] Documentation update
- [ ] Refactoring

## Testing
- [ ] All existing tests pass
- [ ] New tests added
- [ ] Coverage maintained/improved

## Checklist
- [ ] Code follows style guidelines
- [ ] Self-review completed
- [ ] Type hints added
- [ ] Docstrings updated
- [ ] Changelog updated (if applicable)
```

### Review Criteria

- ✅ All CI checks pass
- ✅ Code is readable and maintainable
- ✅ Tests cover new functionality
- ✅ Documentation is updated
- ✅ No breaking changes without discussion
- ✅ Performance considerations addressed

---

## 📦 Release Process

### Versioning

We follow [Semantic Versioning](https://semver.org/):

- **Major**: Breaking changes
- **Minor**: New features (backward compatible)
- **Patch**: Bug fixes (backward compatible)

### Release Checklist

1. Update version in `pyproject.toml`
2. Update `CHANGELOG.md`
3. Create release branch: `git checkout -b release/v1.x.x`
4. Run full test suite
5. Create PR to main
6. After merge, tag release: `git tag v1.x.x`
7. Push tags: `git push origin --tags`
8. GitHub Actions builds and publishes

### Automated Releases

GitHub Actions workflow handles:
- Building Docker images
- Publishing to PyPI (on version tags)
- Generating release notes
- Creating GitHub releases

---

## 🔍 Issue Reporting

### Bug Reports

Include:
- **Environment**: Python version, OS, dependencies
- **Steps to reproduce**: Minimal code example
- **Expected behavior**: What should happen
- **Actual behavior**: What happens
- **Logs**: Relevant error messages

### Feature Requests

Include:
- **Use case**: Why is this needed?
- **Proposed API**: How should it work?
- **Alternatives considered**: Other approaches

---

## 💬 Getting Help

- **Discord**: [Community Server](https://discord.gg/example)
- **Discussions**: [GitHub Discussions](https://github.com/Seyyed-Hadi-Moeini/document-intelligence-suite/discussions)
- **Issues**: [GitHub Issues](https://github.com/Seyyed-Hadi-Moeini/document-intelligence-suite/issues)

---

## 🏷️ Labels

| Label | Description |
|-------|-------------|
| `good first issue` | Beginner-friendly |
| `help wanted` | Community help needed |
| `bug` | Confirmed bug |
| `feature` | New feature request |
| `documentation` | Documentation improvement |
| `refactor` | Code restructuring |
| `tests` | Test-related |
| `security` | Security-related |

---

Thank you for contributing! 🎉
