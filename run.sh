#!/usr/bin/env bash
# CodeMaster – Quick Start Script
# Usage: bash run.sh

set -e

echo ""
echo "================================================"
echo "  CodeMaster – Flask + MongoDB Startup"
echo "================================================"
echo ""

# Check Python
if ! command -v python3 &>/dev/null; then
  echo "❌ Python 3 not found. Please install Python 3.10+"
  exit 1
fi

# Check MongoDB
if ! command -v mongod &>/dev/null && ! pgrep -x mongod &>/dev/null; then
  echo "⚠️  MongoDB may not be running. Start it with:"
  echo "   macOS:  brew services start mongodb-community"
  echo "   Linux:  sudo systemctl start mongod"
  echo "   Windows: net start MongoDB"
  echo ""
fi

cd backend

# Create venv if not exists
if [ ! -d "venv" ]; then
  echo "📦 Creating Python virtual environment..."
  python3 -m venv venv
fi

# Activate
source venv/bin/activate 2>/dev/null || . venv/Scripts/activate 2>/dev/null || true

# Install deps
echo "📦 Installing dependencies..."
pip install -r requirements.txt -q

echo ""
echo "🚀 Starting CodeMaster server..."
echo "   Open http://localhost:5000 in your browser"
echo ""

python app.py
