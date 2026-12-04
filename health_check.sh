#!/bin/bash
# RATS Dashboard Health Check Script for Linux/RPi

echo "Starting RATS Dashboard Health Check..."
echo ""

# Check if venv exists
if [ ! -d "venv" ]; then
    echo "ERROR: Virtual environment not found!"
    echo "Please run: python3 -m venv venv"
    echo "Then run: source venv/bin/activate"
    echo "Then run: pip install -r requirements.txt"
    exit 1
fi

# Activate virtual environment and run health check
source venv/bin/activate
python health_check.py
