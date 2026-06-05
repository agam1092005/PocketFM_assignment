#!/bin/bash

set -e

# Activate virtual environment
if [ -d "venv" ]; then
    source venv/bin/activate
fi

# Check if .env exists
if [ ! -f ".env" ]; then
    echo "Error: .env file not found"
    echo "Run: cp .env.example .env"
    exit 1
fi

# Run the system
echo "Starting Agentic AIContributor..."
python3 -m src.main "$@"
