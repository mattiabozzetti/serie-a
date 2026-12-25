#!/bin/zsh
set -e
cd "$(dirname "$0")"
if [[ "$(curl -fsS --max-time 2 http://127.0.0.1:8502/_stcore/health 2>/dev/null || true)" == ok ]]; then
    open http://127.0.0.1:8502
else
    exec .venv/bin/python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8502 --server.headless=false
fi
