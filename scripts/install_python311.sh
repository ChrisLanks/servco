#!/bin/bash
# Install Python 3.11 in WSL Ubuntu

set -e

echo "=== Installing Python 3.11 in WSL Ubuntu ==="

# Update package list
echo "Updating package list..."
sudo apt-get update

# Install Python 3.11 and required packages
echo "Installing Python 3.11..."
sudo apt-get install -y software-properties-common
sudo add-apt-repository -y ppa:deadsnakes/ppa
sudo apt-get update
sudo apt-get install -y python3.11 python3.11-venv python3.11-dev python3.11-distutils

# Verify installation
echo ""
echo "Verifying installation..."
python3.11 --version

echo ""
echo "=== Python 3.11 installation complete! ==="
echo "You can now use python3.11 to create virtual environments"

