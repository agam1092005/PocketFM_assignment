#!/bin/bash

set -e

echo "Setting up Agentic AIContributor..."

# Check Python version
python_version=$(python3 --version 2>&1 | grep -oP '(\d+\.\d+)')
required_version="3.11"

if (( $(echo "$python_version < $required_version" | bc -l) )); then
    echo "Error: Python $required_version+ required (found $python_version)"
    exit 1
fi

echo "✓ Python $python_version"

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Upgrade pip
echo "Upgrading pip..."
pip install --upgrade pip

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt

# Create necessary directories
mkdir -p logs
mkdir -p repos
mkdir -p work

# Copy .env.example to .env if .env doesn't exist
if [ ! -f ".env" ]; then
    echo "Creating .env file..."
    cp .env.example .env
    echo "⚠️  Please configure .env with your settings"
fi

echo ""
echo "✓ Setup complete!"
echo ""
echo "Next steps:"
echo "1. Configure .env with your settings"
echo "2. Ensure Ollama is installed: https://ollama.ai"
echo "3. Pull a model: ollama pull mistral"
echo "4. Run Ollama: ollama serve (in a separate terminal)"
echo "5. Run the system: python -m src.main"
