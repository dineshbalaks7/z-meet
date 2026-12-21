#!/usr/bin/env bash
set -euo pipefail
python -m pip install -r requirements-production.txt
python deploy/install_qdrant.py
python -m app.llm.token_budget
