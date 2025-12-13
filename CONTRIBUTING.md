# Contributing to Servco Oil & Propane Integration

Thank you for your interest in contributing!

## Development Setup

1. Fork the repository
2. Clone your fork:
   ```bash
   git clone https://github.com/YOUR_USERNAME/servco.git
   cd servco
   ```

3. Set up a virtual environment:
   ```bash
   python3 -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

4. Install development dependencies:
   ```bash
   pip install -r requirements_test.txt
   ```

## Running Tests

```bash
pytest tests/ -v
```

With coverage:
```bash
pytest tests/ -v --cov=custom_components/servco --cov-report=html
```

## Linting

Run linting checks:
```bash
pylint custom_components/servco
black --check custom_components/servco
pycodestyle custom_components/servco
```

## Code Style

- Follow PEP 8
- Use type hints
- Format code with Black (line length 100)
- Run pylint before submitting PRs

## Pre-commit Hooks

Install pre-commit hooks:
```bash
pip install pre-commit
pre-commit install
```

## Submitting Changes

1. Create a feature branch from `main`
2. Make your changes
3. Add tests for new functionality
4. Ensure all tests pass
5. Run linting and fix any issues
6. Submit a pull request

## Pull Request Process

1. Update the README.md if needed
2. Update the version in manifest.json
3. Ensure all CI checks pass
4. Request review from maintainers

