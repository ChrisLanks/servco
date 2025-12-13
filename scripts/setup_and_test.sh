#!/bin/bash
# Setup virtual environment, install dependencies, and run tests

set -e

echo "=== Setting up Servco Integration Development Environment ==="

# Check for Python 3.11, fallback to python3 if not available
if command -v python3.11 &> /dev/null; then
    PYTHON_CMD="python3.11"
    echo "Using Python 3.11"
elif command -v python3 &> /dev/null; then
    PYTHON_CMD="python3"
    PYTHON_VERSION=$($PYTHON_CMD --version 2>&1 | awk '{print $2}')
    echo "Using $PYTHON_CMD (version $PYTHON_VERSION)"
    echo "Note: Python 3.11+ is recommended for full test compatibility"
else
    echo "Error: Python 3 not found. Please install Python 3.11 or later."
    exit 1
fi

# Create virtual environment
echo "Creating virtual environment..."
$PYTHON_CMD -m venv venv

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo "Upgrading pip..."
python -m pip install --upgrade pip

# Install production dependencies
echo "Installing production dependencies..."
pip install -r requirements.txt

# Install test dependencies
echo "Installing test dependencies..."
pip install -r requirements_test.txt

# Run pylint
echo ""
echo "=== Running pylint ==="
pylint custom_components/servco --disable=import-error,no-member,too-few-public-methods,too-many-arguments,too-many-locals,too-many-branches,too-many-statements || true

# Run black (check mode)
echo ""
echo "=== Running black (check mode) ==="
black --check custom_components/servco || true

# Run black (format mode)
echo ""
echo "=== Running black (format mode) ==="
black custom_components/servco

# Run tests
echo ""
echo "=== Running tests ==="
pytest tests/ -v --cov=custom_components/servco --cov-report=term

echo ""
echo "=== Setup and testing complete! ==="

