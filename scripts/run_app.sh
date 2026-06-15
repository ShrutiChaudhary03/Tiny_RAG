#!/bin/bash
source .venv/bin/activate

pkill -f "uvicorn interfaces.api:app"

export JOBLIB_MULTIPROCESSING=0
export LOKY_MAX_CPU_COUNT=1
export OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES
export TOKENIZERS_PARALLELISM=false

echo "Uruchamianie serwera RAG (Backend)..."
uvicorn interfaces.api:app --port 8000 --log-level error > api.log 2>&1 &
API_PID=$!

echo "Czekam na start API (PID: $API_PID)..."
sleep 5

echo "Uruchamianie Interfejsu (Frontend)..."
python interfaces/tui.py

echo "Zamykanie serwera..."
kill $API_PID