#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python -m pip install -r backend/requirements-hosting.txt
python backend/manage.py collectstatic --noinput
python backend/manage.py check
python backend/manage.py migrate --check
