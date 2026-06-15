#!/bin/bash
source .venv/bin/activate

export JOBLIB_MULTIPROCESSING=0
export LOKY_MAX_CPU_COUNT=1
export OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES
export TOKENIZERS_PARALLELISM=false

uvicorn interfaces.api:app --reload --port 8000