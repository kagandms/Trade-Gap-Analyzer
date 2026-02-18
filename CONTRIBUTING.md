# Contributing to Trade Gap Analyzer

Thank you for your interest in contributing! This document provides guidelines for contributing to this project.

## 🚀 Getting Started

### Prerequisites
- Python 3.11+
- PostgreSQL 15+
- Docker & Docker Compose (optional)

### Local Setup

1. **Clone the repository**
   ```bash
   git clone https://github.com/kagandms/trade_gap_analyzer.git
   cd trade_gap_analyzer
   ```

2. **Create virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   pip install -r requirements-dev.txt  # Development dependencies
   ```

4. **Setup pre-commit hooks**
   ```bash
   pip install pre-commit
   pre-commit install
   ```

5. **Configure environment**
   ```bash
   cp .env.example .env
   # Edit .env with your credentials
   ```

## 📋 Development Workflow

### Branch Naming
- `feature/description` - New features
- `fix/description` - Bug fixes
- `docs/description` - Documentation updates
- `refactor/description` - Code refactoring

### Commit Messages
Follow [Conventional Commits](https://www.conventionalcommits.org/):
```
feat: add multi-period analysis
fix: resolve M49 code normalization issue
docs: update README with new CLI options
test: add checkpoint save/load tests
```

### Code Style
- We use **Black** for formatting (line length: 120)
- We use **isort** for import sorting
- We use **flake8** for linting
- Run `pre-commit run --all-files` before committing

## 🧪 Running Tests

```bash
# Run all tests
python -m pytest test_etl.py -v

# Run with coverage
python -m pytest test_etl.py --cov=etl --cov-report=term-missing
```

## 📝 Pull Request Process

1. Ensure all tests pass
2. Update documentation if needed
3. Add tests for new functionality
4. Request review from maintainers

## 🐛 Reporting Issues

Please include:
- Python version
- OS information
- Steps to reproduce
- Expected vs actual behavior
- Relevant log output

## 📄 License

By contributing, you agree that your contributions will be licensed under the MIT License.
