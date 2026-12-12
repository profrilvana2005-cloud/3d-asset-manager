#!/bin/sh
# Mac/Linux: ./run.sh then open http://localhost:8000
cd "$(dirname "$0")/backend" && python3 -m uvicorn app:app --port 8000
