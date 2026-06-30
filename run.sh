#!/usr/bin/env bash
# One-shot launcher for the validator UI.
set -e
cd "$(dirname "$0")"
if [ ! -f .env ]; then
    echo "[setup] copying .env.example -> .env (edit it to add DATABRICKS_TOKEN + endpoints)"
    cp .env.example .env
fi
streamlit run frontend/app.py
